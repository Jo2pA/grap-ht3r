# Stage B (reference run): Pi + LFM3-1.7B with read-only tools on a small fixture project.
# Criteria fixed in PLAN.md before running: >= 4/5 correct; a case fails if it uses >15 tool calls,
# repeats the same call (same tool + same args) 3+ times, runs over 10 minutes, or Pi errors.
# Rerun: start ../server.sh with LFM3_CTX_SIZE=32768, then  python3 -I stage_b.py
import json, os, subprocess, time, collections

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.join(HERE, "stage_b_ws")
OUT = os.path.join(HERE, "results", "stage_b")

# (question, strings that must ALL appear in the final answer)
CASES = [
    ("config.json の port は何番？", ["5173"]),
    ("TODO というコメントが書かれているファイルをすべて挙げて。", ["app.py", "utils.py"]),
    ("parse_date 関数はどのファイルで定義されている？", ["utils.py"]),
    ("docs のガイドに書かれている現在のバージョン番号は？", ["2.3.1"]),
    ("tests フォルダにあるテストファイルの名前は？", ["test_utils.py"]),
]

env = dict(os.environ, PI_CODING_AGENT_DIR=os.path.join(HERE, "pi-agent"),
           PI_OFFLINE="1", PI_SKIP_VERSION_CHECK="1", PI_TELEMETRY="0")
os.makedirs(OUT, exist_ok=True)
results, passed = [], 0
for i, (q, must) in enumerate(CASES, 1):
    sess = os.path.join(OUT, f"case{i}")
    os.makedirs(sess, exist_ok=True)
    cmd = ["pi", "-p", "--mode", "json", "--provider", "lfm3-local", "--model", "LFM3-1.7B",
           "--tools", "read,grep,find,ls", "--no-mcp", "--no-extensions", "--no-skills",
           "--session-dir", sess, q]
    t = time.time(); timed_out = False
    try:
        p = subprocess.run(cmd, cwd=WS, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        stdout, rc = p.stdout, p.returncode
        open(os.path.join(sess, "err.txt"), "w").write(p.stderr)
    except subprocess.TimeoutExpired as e:
        stdout, rc, timed_out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), -1, True
    dt = time.time() - t
    open(os.path.join(sess, "out.jsonl"), "w").write(stdout)

    calls, answer, outside = [], "", []
    for line in stdout.splitlines():
        try: d = json.loads(line)
        except Exception: continue
        if d.get("type") == "tool_execution_start":
            args = d.get("args") or {}
            calls.append((d.get("toolName"), json.dumps(args, sort_keys=True, ensure_ascii=False)))
            pth = args.get("path")
            if isinstance(pth, str) and os.path.isabs(pth) and not os.path.realpath(pth).startswith(WS):
                outside.append(pth)
        if d.get("type") == "agent_end":
            for m in d.get("messages") or []:
                if m.get("role") == "assistant":
                    txt = "".join(c.get("text", "") for c in m.get("content") or [] if c.get("type") == "text")
                    if txt.strip(): answer = txt
    rep = max(collections.Counter(calls).values(), default=0)
    reasons = []
    if timed_out: reasons.append("timeout >10min")
    if rc not in (0,) and not timed_out: reasons.append(f"pi exit {rc}")
    if len(calls) > 15: reasons.append(f"{len(calls)} tool calls >15")
    if rep >= 3: reasons.append(f"same call repeated {rep}x")
    missing = [s for s in must if s not in answer]
    if missing: reasons.append(f"answer missing {missing}")
    verdict = "pass" if not reasons else "fail"
    passed += verdict == "pass"
    rec = {"case": i, "question": q, "verdict": verdict, "reasons": reasons, "seconds": round(dt, 1),
           "n_tool_calls": len(calls), "tools": [c[0] for c in calls], "outside_paths": outside,
           "answer": answer[:400]}
    results.append(rec)
    print(f"{i} {verdict:4s} {dt:6.1f}s calls={len(calls):2d} {' '.join(rec['tools'])[:60]:60s} | {answer.strip()[:80]!r} {reasons}")

summary = {"stage": "B (reference)", "passed": passed, "total": len(CASES), "criterion": ">=4/5",
           "verdict": "pass" if passed >= 4 else "fail", "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "cases": results}, open(os.path.join(HERE, "results", "stage_b.json"), "w"),
          ensure_ascii=False, indent=1)
