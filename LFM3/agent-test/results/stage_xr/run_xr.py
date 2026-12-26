"""段階XR: 大きな書き換え 4 件（tasks_xr.json）を、依頼を丸ごと 1 回の Pi に渡して回す（段階DY の組A と同じ形、題材は pantry）。
手に分けない・Jev に送らない・ルナを呼ばない・やり直さない。Pi の時間の上限だけ 600 秒→1800 秒に延ばす（Bonsai 2.5 が遅いため、両方のモデルに同じ上限）。
合否は check_xr.py（回す前に固定、validate_xr.py で検算済み）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && MODEL=bonsai25 REP=1 python3 -I results/stage_xr/run_xr.py [ID ...]（MODEL は bonsai25 か lfm3。済んだ件は飛ばす）
段階XRG: GUARD_BUDGET=30 MODEL=lfm3 REP=1 python3 -I results/stage_xr/run_xr.py（道具の上限 30、結果は XR_results_lfm3_g30_r1.json）
段階XNT: MODEL=nanbeige_nt REP=1 python3 -I results/stage_xr/run_xr.py（~/Desktop/Void/Nanbeige43/server_nothink.sh を :8143 で先に起動）
段階G09-0: TASKSET=hx|hy MODEL=lfm3 REP=1 python3 -I results/stage_xr/run_xr.py（結果は XR_results_hx_lfm3_r1.json など）
段階XN: MODEL=nanbeige REP=1 python3 -I results/stage_xr/run_xr.py（~/Desktop/Void/Nanbeige43/server.sh を :8143 で先に起動）
"""
import json, os, shutil, subprocess, sys, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE); ROOT = os.path.dirname(RES); MB = os.path.join(RES, "stage_mb")
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import lfm_run, pi_run, check_xr  # noqa: E402
MODEL = os.environ.get("MODEL", "bonsai25"); REP = os.environ.get("REP", "1")
assert MODEL in ("bonsai25", "lfm3", "nanbeige", "nanbeige_nt"), MODEL
TIMEOUT = 1800
COMMON = ("作業フォルダはこのフォルダ（小さな Python の台所の在庫一覧 pantry）です。このフォルダの中だけを読み書きしてください。"
          "テストは python3 -m unittest discover -s tests で回せます。依頼にないファイルは変えないでください。\n\n依頼:\n{req}\n")
# 段階XL（2026-12-18）: VARIANT=autotest のときだけ、COMMON の末尾に 1 行足す（テストが自動で回ることを知らせるだけ。禁止は足さない）。既定は今までと同じ文。
VARIANT = os.environ.get("VARIANT", "")
if VARIANT == "autotest":
    COMMON = COMMON.replace("\n\n依頼:", "\nファイルを編集・作成するたびに、テストは自動で回り、その結果が道具の返事の末尾に [check] として付きます。\n\n依頼:")
assert VARIANT in ("", "autotest"), VARIANT
TEST_CMD = "r=0; python3 -B -m unittest discover -s tests >/dev/null 2>&1 || { python3 -B -m unittest discover -s tests; r=1; }; python3 -I -B " + os.path.join(ROOT, "guard", "undefined_names.py") + " || r=1; exit $r"
lfm_run.classify = lambda q: "edit"   # 段階DY の組A と同じ
_pi = pi_run.run
def _run_long(*a, **k):
    k["timeout"] = TIMEOUT; return _pi(*a, **k)
pi_run.run = _run_long
PROFILES = {   # provider, model id, sandbox, Pi の設定フォルダ（段階XN で nanbeige を足した。bonsai25 の値は元のまま）
    "bonsai25": ("bonsai25-local", "/Users/YOU/Desktop/Void/Bonsai25/model", os.path.join(MB, "pi_sandbox_mb.sb"), os.path.join(MB, "pi-agent-b")),
    "nanbeige": ("nanbeige-local", "/Users/YOU/Desktop/Void/Nanbeige43/model", os.path.join(HERE, "pi_sandbox_xn.sb"), os.path.join(HERE, "pi-agent-n")),
    "nanbeige_nt": ("nanbeige-local", "/Users/YOU/Desktop/Void/Nanbeige43/model", os.path.join(HERE, "pi_sandbox_xn.sb"), os.path.join(HERE, "pi-agent-n")),   # 段階XNT: 中身は nanbeige と同じ。違いはサーバー（server_nothink.sh）で、結果の名前を分けるためだけの別名
}
if MODEL in PROFILES:   # 段階MB・MBG と同じ差し替え（provider/model・sandbox・Pi の設定フォルダ）
    import subprocess as _sp
    _PROV, _MID, _SB, _AD = PROFILES[MODEL]
    pi_run.SANDBOX = _SB
    def _sub_run(cmd, *a, **k):
        if isinstance(cmd, list) and "pi" in cmd:
            cmd = [_PROV if x == "lfm3-local" else _MID if x == "LFM3-1.7B" else x for x in cmd]
            cmd = [_SB if x.endswith("pi_sandbox.sb") else x for x in cmd]
            if "env" in k: k["env"] = dict(k["env"], PI_CODING_AGENT_DIR=_AD)
        return _sp.run(cmd, *a, **k)
    pi_run.subprocess = types.SimpleNamespace(run=_sub_run, TimeoutExpired=_sp.TimeoutExpired, DEVNULL=_sp.DEVNULL, PIPE=_sp.PIPE)
GB = os.environ.get("GUARD_BUDGET", "12")   # 段階XRG: 上限を変えた回は名前を分ける（既定 12 は XR と同じ名前）
TAG = f"{MODEL}_r{REP}" if GB == "12" else f"{MODEL}_g{GB}_r{REP}"
if VARIANT: TAG = TAG.replace(f"_r{REP}", f"_{VARIANT}_r{REP}")
OUT = os.path.join(HERE, f"XR_results_{TAG}.json"); WS_ROOT = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/XR_{TAG}")
TASKS = json.load(open(os.path.join(HERE, "tasks_xr.json")))["tasks"]
TASKSET = os.environ.get("TASKSET", "xr"); assert TASKSET in ("xr", "hx", "hy"), TASKSET   # 段階G09-0（2026-12-19）: 新しい課題セットを丸ごと 1 回で回す。既定 xr は今までと同じ
JUDGE, FXD = check_xr.check, check_xr.FX["pantry"]
if TASKSET != "xr":
    sys.path.insert(0, os.path.join(RES, f"stage_{TASKSET}")); _m = __import__(f"check_{TASKSET}")
    TASKS = json.load(open(os.path.join(RES, f"stage_{TASKSET}", f"tasks_{TASKSET}.json")))["tasks"]; JUDGE = _m.check
    TAG = f"{TASKSET}_{TAG}"; OUT = os.path.join(HERE, f"XR_results_{TAG}.json"); WS_ROOT = os.path.expanduser(f"~/Desktop/Void/LFM3/dy_ws/XR_{TAG}")
    if TASKSET == "hy": FXD = os.path.join(RES, "stage_dy", "fixture"); COMMON = COMMON.replace("台所の在庫一覧 pantry", "本の一覧 shelf")
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
ids = sys.argv[1:]
for task in TASKS:
    i = task["id"]
    if (ids and i not in ids) or i in res: continue
    load1 = os.getloadavg()[0]
    if load1 > 8: print(f"stop: load {load1:.2f} > 8 before {i}", flush=True); break
    d = os.path.join(HERE, f"runs_{TAG}", i); ws = os.path.join(WS_ROOT, i)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.rmtree(ws, ignore_errors=True)
    shutil.copytree(FXD, ws, ignore=shutil.ignore_patterns("__pycache__"))
    prompt = COMMON.format(req=task["request"]); open(os.path.join(d, "prompt.txt"), "w").write(prompt)
    t = time.time()
    r = lfm_run.solve(prompt, ws, os.path.join(d, "run"), test_cmd=TEST_CMD, do_review=False)
    sec = round(time.time() - t, 1)
    fin = JUDGE(i, ws)
    json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(d, "diff.txt"), "w").write(subprocess.run(["diff", "-ruN", "-x", "__pycache__", "-x", ".pi", FXD, ws], capture_output=True, text=True).stdout)
    res[i] = {"pass": fin["pass"], "tests_ok": fin["tests_ok"], "probe_ok": fin["probe_ok"], "probe_err": fin.get("probe_err"), "outside_allowed": fin["outside_allowed"],
              "changed": fin["changed"], "mech": r.get("status_mechanical"), "reasons": r.get("reasons"), "n_tool_calls": r.get("n_tool_calls"),
              "sec": sec, "load_before": round(load1, 2), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(TAG, i, "pass" if fin["pass"] else "FAIL", f"{sec}s", "tests", fin["tests_ok"], "outside", fin["outside_allowed"], fin.get("probe_err") or "", r.get("status_mechanical"), flush=True)
