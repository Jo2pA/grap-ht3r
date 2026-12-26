"""段階MBG: 段階EG（LFM3 が 14/18 だった multi_file_edit 6 件×3 回）を、同じ条件で Ternary Bonsai 2.5 27B（127.0.0.1:8142、考えない使い方）で回す。
段階EG の台本 run_eg.py の写し。足したのは段階MB と同じ差し替え（欄の埋めの宛先・Pi の provider/model・sandbox・Pi の設定フォルダ）と、
EG 当時の形にそろえる R.MULTI_V2 = False（最後の関所とやり直しを使わない）だけ。Jev 0・ルナ 0 は EG と同じ。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_mbg/run_mbg.py、REP=2 …、REP=3 …（済んだ件は飛ばす）
"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE); EGD = os.path.join(RES, "stage_eg"); MB = os.path.join(RES, "stage_mb")
for p in ("stage_eb", "stage_ec"): sys.path.insert(0, os.path.join(RES, p))
import run_eb as R, check_eb, check_ec2  # noqa: E402
R.MULTI_V2 = False  # EG 当時の形
import pi_run, types, subprocess as _sp  # noqa: E402
R.LFM = "http://127.0.0.1:8142/v1/chat/completions"
_fill = R.fill_slots
def _post(req, *a, **k): return _orig_urlopen(req, *a, **k)
import urllib.request as _ur
_orig_urlopen = _ur.urlopen
def _urlopen(req, *a, **k):  # 欄の埋めの本文に model を足す（mlx-vlm は model が要る）
    if hasattr(req, "full_url") and req.full_url == R.LFM and req.data:
        b = json.loads(req.data); b.setdefault("model", "/Users/YOU/Desktop/Void/Bonsai25/model"); req = _ur.Request(req.full_url, json.dumps(b, ensure_ascii=False).encode(), dict(req.headers))
    return _orig_urlopen(req, *a, **k)
R.urllib.request.urlopen = _urlopen
pi_run.SANDBOX = os.path.join(MB, "pi_sandbox_mb.sb")
def _run(cmd, *a, **k):
    if isinstance(cmd, list) and "pi" in cmd:
        cmd = ["bonsai25-local" if x == "lfm3-local" else "/Users/YOU/Desktop/Void/Bonsai25/model" if x == "LFM3-1.7B" else x for x in cmd]
        cmd = [os.path.join(MB, "pi_sandbox_mb.sb") if x.endswith("pi_sandbox.sb") else x for x in cmd]
        if "env" in k: k["env"] = dict(k["env"], PI_CODING_AGENT_DIR=os.path.join(MB, "pi-agent-b"))
    return _sp.run(cmd, *a, **k)
pi_run.subprocess = types.SimpleNamespace(run=_run, TimeoutExpired=_sp.TimeoutExpired, DEVNULL=_sp.DEVNULL, PIPE=_sp.PIPE)
REP = os.environ.get("REP", "1")  # 繰り返しの番号（2026-11-30 追加）。1 は最初の回の置き場のまま
SUF = "" if REP == "1" else f"_r{REP}"
R.OUT_P = os.path.join(HERE, f"MBG_results{SUF}.json"); R.WS_ROOT = os.path.join(R.run_dy.WS_ROOT, f"MBG{SUF}"); R.USE_ENTRY = False
ED = {r["id"]: r for r in json.load(open(os.path.join(RES, "stage_ed", "ed.json")))["rows"]}
STEP_SHELF = R.STEP_PROMPT; STEP_PANTRY = STEP_SHELF.replace("小さな Python の本の一覧 shelf", "小さな Python の台所の在庫一覧 pantry")
def jev(request):  # 送らない。型は multi_file_edit に決め、入口を通す
    return {"fits": 1.0, "which": "multi_file_edit", "sec": 0, "note": "not sent; forced multi_file_edit (stage MBG = EG)"}
R.jev = jev
def luna_whole(task, ws, d, orig):  # ルナは呼ばない
    R.run_dy_d.restore(ws, orig); return {"skipped": "stage MBG: no Luna"}
R.luna_whole = luna_whole
CUR = {}
_make_steps = R.make_steps
def make_steps(tid, slots, ws):  # 段階EF で変えるのはここだけ
    st = _make_steps(tid, slots, ws)
    if tid == "multi_file_edit":
        for x in st:
            f = x["files"][0]
            x["instruction"] = f"次の依頼のうち、{f} で行う分だけを行って。ほかのファイルの分は別の手で行う（ここでは変えない）。\n依頼: {CUR['request']}"
    return st
R.make_steps = make_steps
sys.path.insert(0, EGD); import smoke  # noqa: E402  段階EG で足すのはここだけ（-I では自分のフォルダが sys.path に入らない）
_check_step = R.check_step
def check_step(ws, st, before, mode):
    why = _check_step(ws, st, before, mode)
    if mode == "full" and not why:
        why = smoke.smoke(ws)[0]
    return why
R.check_step = check_step
TASKS = {t["id"]: t for t in json.load(open(os.path.join(RES, "stage_dy", "tasks.json")))["tasks"] + json.load(open(os.path.join(RES, "stage_eb", "tasks_heldout.json")))["tasks"]
         + json.load(open(os.path.join(RES, "stage_ec", "tasks_ec2.json")))["tasks"]}
IDS = ["T3-1", "T3-3", "T3-5", "H-5", "P-7", "P-8"]
R.GOLD = {i: "multi_file_edit" for i in IDS}
ids = sys.argv[1:]
for i in IDS:
    res = R.results()
    if (ids and i not in ids) or i in res: continue
    task = TASKS[i]; pantry = i.startswith("P-")
    R.STEP_PROMPT = STEP_PANTRY if pantry else STEP_SHELF
    fx = check_ec2.FIXTURE if pantry else check_eb.check_dy.FIXTURE
    d = os.path.join(HERE, "runs" + SUF, i); ws = os.path.join(R.WS_ROOT, i, "ws")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.rmtree(os.path.dirname(ws), ignore_errors=True)
    shutil.copytree(fx, ws, ignore=shutil.ignore_patterns("__pycache__"))
    CUR['request'] = task['request']
    t = time.time(); rec = R.run_one(task, d, ws); rec["luna_calls"] = 0
    fin = check_ec2.check(i, ws) if pantry else check_eb.check_any(i, ws)
    json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(d, "diff.txt"), "w").write(subprocess.run(["diff", "-ru", "-x", ".luna", "-x", "LUNA_WORKLOG.md", "-x", "docs", "-x", "__pycache__", fx, ws], capture_output=True, text=True).stdout)
    lfm_ok = rec["route"] == "lfm3"
    res = R.results(); res[i] = {**rec, "lfm_route_done": lfm_ok, "pass": bool(lfm_ok and fin["pass"]), "check_pass_raw": fin["pass"], "probe_err": fin.get("probe_err"),
                                 "outside_allowed": fin.get("outside_allowed"), "jev_ed": {k: ED[i][k] for k in ("g_old", "t_old", "entry")},
                                 "sec": round(time.time() - t, 1), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(res, open(R.OUT_P, "w"), ensure_ascii=False, indent=1)
    print(i, "pass" if res[i]["pass"] else "FAIL", "slots", rec.get("slots"), "steps", [(s["k"], s["ok"]) for s in rec["steps"]], rec.get("fallback_why") or "",
          fin.get("probe_err") or "", f"{res[i]['sec']}s", flush=True)
