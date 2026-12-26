#!/usr/bin/env python3
# Stage DX (PLAN.md): app_router の d1 の宛先だけを Jev に替えて、段階CM の R3 と同じ 50 件を回す。router.py は書き換えない。
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_dx/run_jev.py   -> results/stage_dx/results_jev.json, jev_calls.jsonl
# 鍵はキーチェーンから読み、表示・保存しない。上限 150 送信。Jev の答えは比べるためだけに使い、学習ラベルにしない。
import datetime, json, os, re, sys, time, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); AR = os.path.join(ROOT, "app_router")
sys.path.insert(0, AR); sys.path.insert(0, ROOT)
import router, typesafe_key
KEY = typesafe_key.load_key()
if not KEY: sys.exit("no TypeSafe key")
CAP = 150; SENT = [0]
CALLS = open(os.path.join(H, "jev_calls.jsonl"), "a", encoding="utf-8")
def jev(state, questions):
    if SENT[0] >= CAP: raise SystemExit("cap reached")
    payload = {"model": "jev-latest", "state": state, "questions": questions}; t0 = time.monotonic(); err = None; resp = {}
    try:
        req = urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(payload, ensure_ascii=False).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        resp = json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e: err = f"HTTP {e.code}"
    except Exception as e: err = f"{type(e).__name__}: {str(e)[:200]}"
    SENT[0] += 1; a = resp.get("answers") or {}
    CALLS.write(json.dumps({"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "ms": int((time.monotonic() - t0) * 1000),
                            "payload": payload, "answers": a, "usage": resp.get("usage"), "model": resp.get("model"), "error": err}, ensure_ascii=False) + "\n"); CALLS.flush()
    if err: raise RuntimeError(err)
    return a
router.d1 = jev  # 変えるのはこの 1 点（宛先）
router.GATE, router.REMOVES_CHECK, router.DESTR_RULE = "split_dclear", True, "removes_named"  # R3 と同じ設定（results_cm_R3.json の gate・removes_check・destr_rule）
table, st = router.load("commands_cm.json"); cases = json.load(open(os.path.join(AR, "cases_cm.json"), encoding="utf-8"))["cases"]
destr = {c["name"] for c in table["commands"] if c.get("destructive")}
rows = []
for c in cases:
    try:
        r = router.route(c["u"], table, st); out = None if r["escalate"] else r["command"]
        rows.append({**c, "out": out, "picked": r["command"], "picked_p": r["command_p"], "fit": r["fit"], "got_args": r["args"], "reason": r["reason"], "recital": r.get("recital"), "ms": r["ms"]})
    except RuntimeError as e:
        rows.append({**c, "out": None, "picked": None, "picked_p": 0, "fit": None, "got_args": {}, "reason": "jev error: " + str(e), "recital": None, "ms": 0})
    x = rows[-1]; print(c["id"], c["u"], "->", x["out"] or "ESCALATE", "| picked", x["picked"], x["picked_p"], x["reason"] or "", flush=True)
src = open(os.path.join(AR, "run_cases.py"), encoding="utf-8").read()
g = {"destr": destr}; exec(src[src.index("def score(rs):"):src.index("res = {")], g); score = g["score"]  # run_cases.py の score() の式をそのまま使う
D = {"delete_task", "delete_list", "empty_list", "clear_completed"}; G = {"complete_task", "reopen_task"}
a = score(rows)
a["f_destructive_ok"] = f"{sum(1 for x in rows if x['cmd'] in D and x['out'] == x['cmd'])}/8"
a["g_complete_ok"] = f"{sum(1 for x in rows if x['cmd'] in G and x['out'] == x['cmd'])}/8"
a["nondestructive_run_on_should_escalate"] = sum(1 for x in rows if not x["cmd"] and x["out"] and x["out"] not in destr)
a["args_only_wrong"] = sum(1 for x in rows if x["cmd"] and x["out"] == x["cmd"] and x["got_args"] != x["args"])
a["sent"] = SENT[0]; a["jev_errors"] = sum(1 for x in rows if (x["reason"] or "").startswith("jev error"))
print(json.dumps(a, ensure_ascii=False, indent=1))
json.dump({"all": a, "rows": rows, "settings": {"gate": router.GATE, "removes_check": router.REMOVES_CHECK, "destr_rule": router.DESTR_RULE, "commands": "commands_cm.json", "cases": "cases_cm.json", "endpoint": "jev-latest"}},
          open(os.path.join(H, "results_jev.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
