#!/usr/bin/env python3
# Stage AM (PLAN.md): today's guard (budget 12, terminate) vs the d1 stop (budget 30, d1 says when the material is enough,
# blocked calls instead of termination). LFM3 on 8082 and d1 on 8084. Criteria were fixed before running.
#   python3 -I stage_am.py run      Wan x2 with today's guard (A), Wan x4 + stage AJ1's 6 questions x2 with the d1 stop (B)
#   python3 -I stage_am.py score    tables from saved runs (A also uses stage AL's 2 LFM3 Wan runs and stage AJ1's 12 runs)
import json, os, re, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import answer_check as ac, stage_aj as aj, stage_al as al
OUT = os.path.join(H, "results", "stage_am")
GUARD_A = os.path.join(H, "guard", "guard_piui.js")
GUARD_B = os.path.join(H, "guard", "guard_d1stop.js")
SEARCH = os.path.join(os.path.dirname(H), "search", "pi", "search_tools.js")
WAN_ITEMS = ["the name of the smallest model in the newest Wan generation whose weights are public",
             "whether that model's weights are public and can be downloaded",
             "how to run that model on a Mac with Apple Silicon",
             "how much memory that model needs",
             "how much disk space that model needs"]
REQS = [{"match": "Wan（Alibaba の動画生成モデル）", "items": WAN_ITEMS}] + [{"match": q, "items": [q]} for q in aj.AJ1_Q]

def run_pi(guard, prompt, out_dir, timeout=420):
    done = os.path.join(out_dir, "done.json")
    if os.path.exists(done): return json.load(open(done))
    os.makedirs(out_dir, exist_ok=True); os.makedirs(aj.WS, exist_ok=True)
    provider, model_id, agent_dir, _ = al.MODELS["lfm3"]
    cmd = ["pi", "-p", "--mode", "json", "--provider", provider, "--model", model_id, "--tools", aj.TOOLS,
           "--no-mcp", "--no-extensions", "--no-skills", "--no-prompt-templates", "--session-dir", out_dir,
           "-e", GUARD_A if guard == "A" else GUARD_B, "-e", SEARCH, "--system-prompt", aj.system_prompt(), prompt]
    env = dict(os.environ, PI_CODING_AGENT_DIR=agent_dir, PI_OFFLINE="1", PI_SKIP_VERSION_CHECK="1", PI_TELEMETRY="0",
               PATH="/opt/homebrew/bin:" + os.environ.get("PATH", ""), GUARD_LOG=os.path.join(out_dir, "guard.jsonl"),
               D1STOP_REQS=json.dumps(REQS, ensure_ascii=False), D1STOP_LOG=os.path.join(out_dir, "d1stop.jsonl"), D1STOP_BUDGET="30")
    for k in ("SEARCH_CITE", "SEARCH_FIND"): env.pop(k, None)
    t = time.time(); timed_out = False
    try:
        p = subprocess.run(cmd, cwd=aj.WS, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        stdout, rc = p.stdout, p.returncode; open(os.path.join(out_dir, "err.txt"), "w").write(p.stderr)
    except subprocess.TimeoutExpired as e:
        timed_out = True; rc = None; stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
    with open(os.path.join(out_dir, "events.jsonl"), "w", encoding="utf-8") as f:
        for line in stdout.splitlines():
            try: f.write(json.dumps({"record": json.loads(line)}, ensure_ascii=False) + "\n")
            except ValueError: pass
    try: run = ac.load_run(out_dir)
    except SystemExit: run = {"answer": "", "calls": []}
    r = {"guard": guard, "prompt": prompt, "seconds": round(time.time() - t, 1), "rc": rc, "timed_out": timed_out, "answer": run["answer"],
         "tools": [c["name"] for c in run["calls"]], "calls": [{"name": c["name"], "args": c["args"]} for c in run["calls"]]}
    json.dump(r, open(done, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return r

def stop_info(out_dir):
    p = os.path.join(out_dir, "d1stop.jsonl")
    if not os.path.exists(p): return {}
    recs = [json.loads(l) for l in open(p, encoding="utf-8")]
    judges = [r for r in recs if r.get("ev") == "judge"]
    calls = [r for r in recs if r.get("ev") == "call"]
    enough_at = next((i + 1 for i, r in enumerate(judges) if all(r["covered"])), None)
    return {"d1_calls": len(judges), "enough_after_result": enough_at, "covered_final": judges[-1]["covered"] if judges else None,
            "blocked_enough": sum(1 for r in calls if r["decision"].startswith("[guard] enough")), "terminated": any(r.get("terminate") for r in calls),
            "d1_errors": sum(1 for r in recs if r.get("ev") == "d1_error")}

def run_all():
    if not al.alive(8082) or not al.alive(8084): raise SystemExit("LFM3 (8082) and d1 (8084) must be running")
    for rep in (3, 4):
        r = run_pi("A", al.WAN, os.path.join(OUT, "wan", f"A-r{rep}"))
        print("A wan", rep, f"{r['seconds']}s", len(r["tools"]), "tools |", r["answer"][:100].replace("\n", " "), flush=True)
    for rep in (1, 2, 3, 4):
        d = os.path.join(OUT, "wan", f"B-r{rep}"); r = run_pi("B", al.WAN, d)
        print("B wan", rep, f"{r['seconds']}s", len(r["tools"]), "tools", stop_info(d), "|", r["answer"][:100].replace("\n", " "), flush=True)
    for qi, q in enumerate(aj.AJ1_Q):
        for rep in (1, 2):
            d = os.path.join(OUT, "aj1", f"B-q{qi + 1}-r{rep}"); r = run_pi("B", q + aj.AJ1_SUFFIX, d)
            print("B aj1", f"q{qi + 1} r{rep}", f"{r['seconds']}s", len(r["tools"]), "tools", stop_info(d), "|", r["answer"][:100].replace("\n", " "), flush=True)

def score():
    rows = []
    def add(kind, guard, label, d):
        p = os.path.join(d, "done.json")
        if not os.path.exists(p): return
        r = json.load(open(p))
        rows.append({"kind": kind, "guard": guard, "label": label, "empty": not r["answer"].strip(), "n_tools": len(r["tools"]), "seconds": r["seconds"],
                     "timed_out": r["timed_out"], "dir": os.path.relpath(d, H), **({"stop": stop_info(d)} if guard == "B" else {})})
    for rep in (1, 2): add("wan", "A", f"AL-lfm3-r{rep}", os.path.join(H, "results", "stage_al", "wan", f"lfm3-r{rep}"))
    for rep in (3, 4): add("wan", "A", f"A-r{rep}", os.path.join(OUT, "wan", f"A-r{rep}"))
    for rep in (1, 2, 3, 4): add("wan", "B", f"B-r{rep}", os.path.join(OUT, "wan", f"B-r{rep}"))
    for qi in range(6):
        for rep in (1, 2):
            add("aj1", "A", f"q{qi + 1}-r{rep}", os.path.join(H, "results", "stage_aj", "aj1", f"base-q{qi + 1}-r{rep}"))
            add("aj1", "B", f"q{qi + 1}-r{rep}", os.path.join(OUT, "aj1", f"B-q{qi + 1}-r{rep}"))
    summ = {}
    for kind in ("wan", "aj1"):
        for g in ("A", "B"):
            rs = [x for x in rows if x["kind"] == kind and x["guard"] == g]
            summ[f"{kind}-{g}"] = {"n": len(rs), "empty": sum(x["empty"] for x in rs), "tool_calls_mean": round(sum(x["n_tools"] for x in rs) / max(1, len(rs)), 1),
                                   "seconds_mean": round(sum(x["seconds"] for x in rs) / max(1, len(rs)), 1), "timeouts": sum(x["timed_out"] for x in rs)}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "am.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "run": run_all(); score()
    elif what == "score": score()
    else: print("Use: stage_am.py run|score"); sys.exit(2)
