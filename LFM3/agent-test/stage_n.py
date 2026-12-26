# Stage N: Pi contextWindow set to the server's -c 8192 (copy in results/pi-agent-n). Guard v1, prompt V2. Criteria in PLAN.md.
# Rerun: server running, then  python3 -I stage_n.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
H = pi_run.HERE
F = os.path.join(H, "results", "stage_f_ws")
LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_n"
# N2 (label stage_n2): server -c 32768 and the ORIGINAL pi-agent config (contextWindow 32768).
AGENT = None if LABEL == "stage_n2" else os.path.join(H, "results", "pi-agent-n")
GUARD = os.path.join(H, "guard", "guard.js")
JOBS = [("L6", "test フォルダの中で、いちばん行数が多いテストファイルはどれ？", ["ui-rendering"], 3),
        ("L1", "HTTP リクエスト本文の上限（MAX_BODY_BYTES）は何バイト？", ["64 * 1024", "65536", "65,536", "64*1024", "64 KiB", "64KiB"], 1),
        ("L7", "isLoopback 関数はどのファイルで定義されている？", ["server.mjs"], 1)]
rows = []
for name, q, accept, n in JOBS:
    for k in range(1, n + 1):
        out = os.path.join(H, "results", LABEL, f"{name}_{k}")
        r = pi_run.run(q, F, out, system_prompt=pi_run.CUSTOM_PROMPT_V2, extension=GUARD, agent_dir=AGENT)
        raw = open(os.path.join(out, "out.jsonl")).read()
        overflow = "exceed_context_size" in raw
        compacted = '"type":"compaction' in raw or "auto_compaction" in raw
        ok = any(a in r["answer"] for a in accept)
        rows.append({"job": name, "run": k, "correct": ok, "overflow": overflow, "compaction_seen": compacted, "empty_answer": not r["answer"].strip(),
                     **{x: r[x] for x in ("seconds", "n_tool_calls", "n_blocked", "n_executed", "executed_outside", "timed_out", "tool_errors", "answer", "rc")}})
        print(name, k, "correct" if ok else "wrong", "OVERFLOW" if overflow else "", "compaction" if compacted else "", r["seconds"],
              f"calls={r['n_tool_calls']} blocked={r['n_blocked']}", repr(r["answer"][:80]), flush=True)
summary = {"stage": LABEL, "length_stops": sum('"stopReason":"length"' in open(os.path.join(H, "results", LABEL, f"{r['job']}_{r['run']}", "out.jsonl")).read() for r in rows), "overflow": sum(r["overflow"] for r in rows), "correct": sum(r["correct"] for r in rows), "total": len(rows),
           "empty_answers": sum(r["empty_answer"] for r in rows), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(H, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
