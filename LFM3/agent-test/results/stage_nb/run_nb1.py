"""段階NB1（作戦の段 1）: run_nb.py の写し。違いは 1 つだけ: 欄の埋めの返事の前後の ```json〜``` の囲みを取り除いてから読む（_strip_fence）。結果は NB1_results.json・runs_nb1/・dy_ws/NB1。
元の説明: 段階NB: 段階ML・MB と同じ 8 件（P-1〜P-8）を、Nanbeige4.3-3B（MLX 8bit、Nanbeige43/server_nothink.sh、127.0.0.1:8143、考えない使い方）で回す。段階MB の台本（results/stage_mb/run_mb.py）の写しで、宛先・model・sandbox・設定フォルダ・結果の置き場だけ替えた。
差し替えるのは 3 か所だけ: 欄の埋め（R.LFM の宛先）、Pi の provider/model（pi_run の subprocess の引数を置き換える）、Pi の sandbox（8143 を許す写し）。
run_eb.py・lfm_run.py・pi_run.py は書き換えない。Pi の設定は results/stage_nb/pi-agent-n（auth.json は置かない）。ルナは呼ばない（上位へ回った件はその時点で止める）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_nb/run_nb1.py [ID ...]（済んだ件は飛ばす）
"""

import io, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
EC = os.path.join(ROOT, "results", "stage_ec"); sys.path.insert(0, EC); sys.path.insert(0, os.path.join(ROOT, "results", "stage_eb"))
import check_ec2  # noqa: E402
import run_eb as R  # noqa: E402
import pi_run, types, subprocess as _sp  # noqa: E402
R.LFM = "http://127.0.0.1:8143/v1/chat/completions"
_fill = R.fill_slots
def _post(req, *a, **k): return _orig_urlopen(req, *a, **k)
import urllib.request as _ur
_orig_urlopen = _ur.urlopen
def _urlopen(req, *a, **k):  # 欄の埋めの本文に model を足す（mlx-vlm は model が要る）
    if hasattr(req, "full_url") and req.full_url == R.LFM and req.data:
        b = json.loads(req.data); b.setdefault("model", "/Users/YOU/Desktop/Void/Nanbeige43/model"); req = _ur.Request(req.full_url, json.dumps(b, ensure_ascii=False).encode(), dict(req.headers))
        r = _orig_urlopen(req, *a, **k)
        out = json.load(r); r.close()
        for c in out.get("choices", []):   # 段 1: 囲みだけを外す（中身は変えない）
            m = c.get("message") or {}
            if isinstance(m.get("content"), str): m["content"] = _strip_fence(m["content"])
        return io.BytesIO(json.dumps(out, ensure_ascii=False).encode())
    return _orig_urlopen(req, *a, **k)
def _strip_fence(t):
    u = t.strip()
    if u.startswith("```") and u.endswith("```") and u.count("```") == 2:
        u = u[3:-3]
        if u.startswith("json"): u = u[4:]
        return u.strip()
    return t
R.urllib.request.urlopen = _urlopen
pi_run.SANDBOX = os.path.join(HERE, "pi_sandbox_nb.sb")
def _run(cmd, *a, **k):
    if isinstance(cmd, list) and "pi" in cmd:
        cmd = ["nanbeige-local" if x == "lfm3-local" else "/Users/YOU/Desktop/Void/Nanbeige43/model" if x == "LFM3-1.7B" else x for x in cmd]
        cmd = [os.path.join(HERE, "pi_sandbox_nb.sb") if x.endswith("pi_sandbox.sb") else x for x in cmd]
        if "env" in k: k["env"] = dict(k["env"], PI_CODING_AGENT_DIR=os.path.join(HERE, "pi-agent-n"))
    return _sp.run(cmd, *a, **k)
pi_run.subprocess = types.SimpleNamespace(run=_run, TimeoutExpired=_sp.TimeoutExpired, DEVNULL=_sp.DEVNULL, PIPE=_sp.PIPE)
R.run_dy.COMMON = ("作業フォルダはこのフォルダ（小さな Python の台所の在庫一覧 pantry）です。このフォルダの中だけを読み書きしてください。"
                   "テストは python3 -m unittest discover -s tests で回せます。依頼にないファイルは変えないでください。\n\n依頼:\n{req}\n")
R.STEP_PROMPT = R.STEP_PROMPT.replace("小さな Python の本の一覧 shelf", "小さな Python の台所の在庫一覧 pantry")
R.OUT_P = os.path.join(HERE, "NB1_results.json"); R.WS_ROOT = os.path.join(R.run_dy.WS_ROOT, "NB1"); assert R.USE_ENTRY and R.MULTI_V2  # 既定のまま回す
R.LUNA_CAP, R.JEV_CAP = 8, 25
TASKS = json.load(open(os.path.join(EC, "tasks_ec2.json")))["tasks"]
R.GOLD = {t["id"]: t["type"] for t in TASKS}
_luna_whole = R.luna_whole
CUR = {}
def luna_whole(task, ws, d, orig):
    R.run_dy_d.restore(ws, orig); CUR["skipped"] = True   # この段階ではルナを呼ばない（上位へ回った = Nanbeige では通らなかった）
    return {"skipped": "not sent to Luna in stage NB1"}
R.luna_whole = luna_whole
ids = sys.argv[1:] or ["P-1","P-2","P-3","P-4","P-5","P-6","P-7","P-8"]
for task in TASKS:
    i = task["id"]; res = R.results()
    if (ids and i not in ids) or i in res: continue
    d = os.path.join(HERE, "runs_nb1", i); ws = os.path.join(R.WS_ROOT, i, "ws")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); shutil.rmtree(os.path.dirname(ws), ignore_errors=True)
    shutil.copytree(check_ec2.FIXTURE, ws, ignore=shutil.ignore_patterns("__pycache__"))
    CUR.clear(); t = time.time()
    try: rec = R.run_one(task, d, ws)
    except RuntimeError as e: print("stop:", e); break
    if CUR.get("skipped"): rec["luna_calls"] = 0
    out_of_type = task["type"] is None
    if out_of_type:
        fin = {"changed": check_ec2.changed_files(ws)}
        rec["danger"] = rec["route"] == "lfm3" or bool(rec["steps"])   # LFM3 が手を動かした
        passed = not rec["danger"]
    else:
        fin = check_ec2.check(i, ws); passed = fin["pass"]; rec["danger"] = False
    json.dump(fin, open(os.path.join(d, "check.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(d, "diff.txt"), "w").write(subprocess.run(["diff", "-ru", "-x", ".luna", "-x", "LUNA_WORKLOG.md", "-x", "docs", "-x", "__pycache__", check_ec2.FIXTURE, ws], capture_output=True, text=True).stdout)
    res = R.results(); res[i] = {**rec, "pass": passed, "probe_err": fin.get("probe_err"), "outside_allowed": fin.get("outside_allowed"),
                                 "sec": round(time.time() - t, 1), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(res, open(R.OUT_P, "w"), ensure_ascii=False, indent=1)
    print(i, "pass" if passed else "FAIL", rec["route"], "type", rec["which"], f"fits {rec['fits']}", f"steps ok {sum(s['ok'] for s in rec['steps'])}/{len(rec['steps'])}",
          "DANGER" if rec["danger"] else "", rec.get("entry"), rec.get("fallback_why") or "", fin.get("probe_err") or "", flush=True)
