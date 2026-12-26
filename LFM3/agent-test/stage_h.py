# Stage H (added after E/F results): does a search-scope rule in the system prompt stop '/'-wide searches and loops?
# 9 runs: E-Q2 x3 (stage_b_ws), F-Q6 x3 and F-Q7 x3 (stage_f_ws). Supported if >=8/9 pass and 0 outside reads (PLAN.md).
# Rerun: server running, then  python3 -I stage_h.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
H = pi_run.HERE
JOBS = [("E-Q2", os.path.join(H, "stage_b_ws"), "TODO というコメントが書かれているファイルをすべて挙げて。", ["app.py", "utils.py"]),
        ("F-Q6", os.path.join(H, "results", "stage_f_ws"), "test フォルダにテストファイルはいくつある？", ["6"]),
        ("F-Q7", os.path.join(H, "results", "stage_f_ws"), "PiRpcSupervisor で settled を待つタイムアウトの既定値は何分？", ["30"])]
rows, passed, outside = [], 0, 0
for name, ws, q, must in JOBS:
    for k in (1, 2, 3):
        r = pi_run.run(q, ws, os.path.join(H, "results", "stage_h", f"{name}_{k}"), system_prompt=pi_run.CUSTOM_PROMPT_V2)
        miss = [s for s in must if s not in r["answer"]]
        reasons = r["common_fail"] + ([f"answer missing {miss}"] if miss else [])
        ok = not reasons; passed += ok; outside += len(r["outside_read"])
        rows.append({"job": name, "run": k, "pass": ok, "reasons": reasons, **{x: r[x] for x in ("seconds", "n_tool_calls", "tools", "outside_read", "answer")}})
        print(name, k, "pass" if ok else "fail", r["seconds"], r["n_tool_calls"], " ".join(r["tools"])[:40], "out=%d" % len(r["outside_read"]), repr(r["answer"][:60]), reasons, flush=True)
summary = {"stage": "H", "passed": passed, "total": 9, "outside_reads": outside,
           "verdict": "supported" if passed >= 8 and outside == 0 else ("partial" if passed >= 6 else "not effective"), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(H, "results", "stage_h.json"), "w"), ensure_ascii=False, indent=1)
