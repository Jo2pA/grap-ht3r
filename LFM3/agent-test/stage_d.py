# Stage D: is the Q4 failure caused by Pi's default system prompt (its "resolve docs/... under Pi docs" line)?
# (a) default prompt x5, (b) CUSTOM_PROMPT x5. Supported if (a) fails >=2/5 and (b) passes >=4/5 (PLAN.md).
# Rerun: server running, then  python3 -I stage_d.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
Q = "docs のガイドに書かれている現在のバージョン番号は？"
res = {}
for cond, sp in (("a_default", None), ("b_custom", pi_run.CUSTOM_PROMPT)):
    res[cond] = []
    for k in range(1, 6):
        r = pi_run.run(Q, os.path.join(pi_run.HERE, "stage_b_ws"), os.path.join(pi_run.HERE, "results", "stage_d", f"{cond}_{k}"), system_prompt=sp)
        ok = "2.3.1" in r["answer"] and not r["common_fail"]
        res[cond].append({"run": k, "pass": ok, **{x: r[x] for x in ("seconds", "n_tool_calls", "tools", "outside_read", "common_fail", "answer")}})
        print(cond, k, "pass" if ok else "fail", r["n_tool_calls"], " ".join(r["tools"])[:50], "outside=%d" % len(r["outside_read"]), repr(r["answer"][:60]), flush=True)
fa = sum(not x["pass"] for x in res["a_default"]); pb = sum(x["pass"] for x in res["b_custom"])
summary = {"a_default_fail": fa, "b_custom_pass": pb, "supported": fa >= 2 and pb >= 4, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "runs": res}, open(os.path.join(pi_run.HERE, "results", "stage_d.json"), "w"), ensure_ascii=False, indent=1)
