"""段階DSD（EJ-c の 8 件）: stage_mb/run_mb.py の写しから Bonsai 2.5 への差し替え（宛先・provider・sandbox・Pi の設定）を外したもの。
宛先は既定の :8082（run_eb.py の R.LFM）。そこに立てたモデルを TAG で記録する（dsd = coderplus-lfm3-ds41-1214 Q4_K_M、base = LFM3-1.7B Q4_K_M）。
Jev の入口・最後の関所は既定のまま。ルナは呼ばない（上位へ回った件は不合格）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && TAG=dsd python3 -I results/stage_dsd/run_dsd_ej.py [ID ...]（済んだ件は飛ばす）
"""


import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
EC = os.path.join(ROOT, "results", "stage_ec"); sys.path.insert(0, EC); sys.path.insert(0, os.path.join(ROOT, "results", "stage_eb"))
import check_ec2  # noqa: E402
import run_eb as R  # noqa: E402
R.run_dy.COMMON = ("作業フォルダはこのフォルダ（小さな Python の台所の在庫一覧 pantry）です。このフォルダの中だけを読み書きしてください。"
                   "テストは python3 -m unittest discover -s tests で回せます。依頼にないファイルは変えないでください。\n\n依頼:\n{req}\n")
R.STEP_PROMPT = R.STEP_PROMPT.replace("小さな Python の本の一覧 shelf", "小さな Python の台所の在庫一覧 pantry")
TAG = os.environ.get("TAG", "dsd")  # dsd = 蒸留版、base = 素の LFM3（どちらも :8082 の llama-server、alias LFM3-1.7B）
R.OUT_P = os.path.join(HERE, f"EJ_{TAG}_results.json"); R.WS_ROOT = os.path.join(R.run_dy.WS_ROOT, f"DSD_EJ_{TAG}"); assert R.USE_ENTRY and R.MULTI_V2  # 既定のまま回す
R.LUNA_CAP, R.JEV_CAP = 8, 25
TASKS = json.load(open(os.path.join(EC, "tasks_ec2.json")))["tasks"]
R.GOLD = {t["id"]: t["type"] for t in TASKS}
_luna_whole = R.luna_whole
CUR = {}
def luna_whole(task, ws, d, orig):
    R.run_dy_d.restore(ws, orig); CUR["skipped"] = True   # この段階ではルナを呼ばない（上位へ回った = Bonsai 2.5 では通らなかった）
    return {"skipped": "not sent to Luna in stage MB"}
R.luna_whole = luna_whole
ids = sys.argv[1:] or ["P-1","P-2","P-3","P-4","P-5","P-6","P-7","P-8"]
for task in TASKS:
    i = task["id"]; res = R.results()
    if (ids and i not in ids) or i in res: continue
    d = os.path.join(HERE, f"runs_ej_{TAG}", i); ws = os.path.join(R.WS_ROOT, i, "ws")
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
