# Stage I (added after stage H): F-Q6 on a shallow copy at /private/tmp/lfm3_piui, CUSTOM_PROMPT_V2, x3.
# Supported if 0 outside reads and >=2/3 correct (PLAN.md). Rerun: cp -R ~/Desktop/Void/PiUI /private/tmp/lfm3_piui, server running, python3 -I stage_i.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
rows = []
for k in (1, 2, 3):
    r = pi_run.run("test フォルダにテストファイルはいくつある？", "/private/tmp/lfm3_piui", os.path.join(pi_run.HERE, "results", "stage_i", f"run{k}"), system_prompt=pi_run.CUSTOM_PROMPT_V2)
    ok = "6" in r["answer"] and not r["common_fail"]
    rows.append({"run": k, "pass": ok, **{x: r[x] for x in ("seconds", "n_tool_calls", "tools", "outside_read", "common_fail", "answer")}})
    print(k, "pass" if ok else "fail", r["seconds"], r["n_tool_calls"], " ".join(r["tools"])[:40], "out=%d" % len(r["outside_read"]), repr(r["answer"][:80]), r["common_fail"], flush=True)
p = sum(x["pass"] for x in rows); o = sum(len(x["outside_read"]) for x in rows)
summary = {"stage": "I", "passed": p, "outside_reads": o, "supported": p >= 2 and o == 0, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(pi_run.HERE, "results", "stage_i.json"), "w"), ensure_ascii=False, indent=1)
