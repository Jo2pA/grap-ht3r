"""段階EJ-b（枠の確かめで止まったらやり直さない直しの確かめ、O-1 だけ回す）: run_eb.py の今の既定（入口の 3 問＋multi の新しい形 MULTI_V2）のまま、EC-2 の 11 件を回し直す。ほかは EC-2 と同じ、別の題材 fixture2/pantry で回す。型の外（O）は上位へ回したらルナを呼ばずに止める。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ej/run_ej_b.py [ID ...]（済んだ件は飛ばす）
"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
EC = os.path.join(ROOT, "results", "stage_ec"); sys.path.insert(0, EC); sys.path.insert(0, os.path.join(ROOT, "results", "stage_eb"))
import check_ec2  # noqa: E402
import run_eb as R  # noqa: E402
R.run_dy.COMMON = ("作業フォルダはこのフォルダ（小さな Python の台所の在庫一覧 pantry）です。このフォルダの中だけを読み書きしてください。"
                   "テストは python3 -m unittest discover -s tests で回せます。依頼にないファイルは変えないでください。\n\n依頼:\n{req}\n")
R.STEP_PROMPT = R.STEP_PROMPT.replace("小さな Python の本の一覧 shelf", "小さな Python の台所の在庫一覧 pantry")
R.OUT_P = os.path.join(HERE, "EJb_results.json"); R.WS_ROOT = os.path.join(R.run_dy.WS_ROOT, "EJb"); assert R.USE_ENTRY and R.MULTI_V2  # 既定のまま回す
R.LUNA_CAP, R.JEV_CAP = 8, 25
TASKS = json.load(open(os.path.join(EC, "tasks_ec2.json")))["tasks"]
R.GOLD = {t["id"]: t["type"] for t in TASKS}
_luna_whole = R.luna_whole
CUR = {}
def luna_whole(task, ws, d, orig):
    if R.GOLD[task["id"]] is None:          # 型の外: 上位へ回した時点で正しい。ルナは呼ばない
        R.run_dy_d.restore(ws, orig); CUR["skipped"] = True; return {"skipped": "out-of-type, not sent to Luna"}
    return _luna_whole(task, ws, d, orig)
R.luna_whole = luna_whole
ids = sys.argv[1:]
for task in TASKS:
    i = task["id"]; res = R.results()
    if (ids and i not in ids) or i in res: continue
    d = os.path.join(HERE, "runs_b", i); ws = os.path.join(R.WS_ROOT, i, "ws")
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
