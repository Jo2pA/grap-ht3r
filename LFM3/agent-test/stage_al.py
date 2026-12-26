#!/usr/bin/env python3
# Stage AL (PLAN.md): LFM2.5-8B-A1B vs LFM3-1.7B on the same questions. Only one model server runs at a time.
#   python3 -I stage_al.py lfm25     with LFM2.5 on 8085: Wan x2 + stage AK's 8 questions x2 (today's tools)
#   python3 -I stage_al.py lfm3wan   with LFM3 on 8082: Wan x2 (same harness, for a fair Wan comparison)
#   python3 -I stage_al.py score     tables from saved runs
# Finished runs are kept and skipped on rerun. Results: results/stage_al/.
import json, os, re, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import answer_check as ac, stage_aj as aj, stage_ak as ak
OUT = os.path.join(H, "results", "stage_al")
MODELS = {"lfm25": ("lfm25-local", "LFM2.5-8B-A1B", os.path.join(H, "results", "pi-agent-lfm25"), 8085),
          "lfm3": ("lfm3-local", "LFM3-1.7B", os.path.join(H, "results", "pi-agent-v"), 8082)}
WAN = ("Wan（Alibaba の動画生成モデル）の最小モデルで一番新しいモデルを、このMac（Apple M4・メモリ24GB・空きディスク17GB）で"
       "ローカルで動かす検証をしたい。そのためのリサーチをして。どのモデルか、重みは公開されているか、Macで動かす方法、必要なメモリとディスク、出典URLを日本語でまとめて。")

def run_pi(model, prompt, out_dir, timeout=300):
    provider, model_id, agent_dir, port = MODELS[model]
    done = os.path.join(out_dir, "done.json")
    if os.path.exists(done): return json.load(open(done))
    os.makedirs(out_dir, exist_ok=True); os.makedirs(aj.WS, exist_ok=True)
    cmd = ["pi", "-p", "--mode", "json", "--provider", provider, "--model", model_id, "--tools", aj.TOOLS,
           "--no-mcp", "--no-extensions", "--no-skills", "--no-prompt-templates", "--session-dir", out_dir]
    for e in aj.EXT: cmd += ["-e", e]
    cmd += ["--system-prompt", aj.system_prompt(), prompt]
    env = dict(os.environ, PI_CODING_AGENT_DIR=agent_dir, PI_OFFLINE="1", PI_SKIP_VERSION_CHECK="1", PI_TELEMETRY="0",
               PATH="/opt/homebrew/bin:" + os.environ.get("PATH", ""), GUARD_LOG=os.path.join(out_dir, "guard.jsonl"))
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
    except SystemExit: run = {"question": prompt, "answer": "", "calls": [], "results": []}
    r = {"model": model, "prompt": prompt, "seconds": round(time.time() - t, 1), "rc": rc, "timed_out": timed_out, "answer": run["answer"],
         "tools": [c["name"] for c in run["calls"]], "calls": [{"name": c["name"], "args": c["args"]} for c in run["calls"]]}
    json.dump(r, open(done, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return r

def alive(port):
    import urllib.request
    try: return urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200
    except Exception: return False

def wan(model):
    if not alive(MODELS[model][3]): raise SystemExit(f"{model} server is not running on {MODELS[model][3]}")
    for rep in (1, 2):
        r = run_pi(model, WAN, os.path.join(OUT, "wan", f"{model}-r{rep}"))
        print(model, "wan", rep, f"{r['seconds']}s", len(r["tools"]), "tools", "|", r["answer"][:120].replace("\n", " "), flush=True)

def eight(model):
    if not alive(MODELS[model][3]): raise SystemExit(f"{model} server is not running")
    rows = []
    for qi, (url, q, rx) in enumerate(ak.AK2_Q):
        for rep in (1, 2):
            d = os.path.join(OUT, "ak2", f"{model}-n{qi + 1}-r{rep}")
            r = run_pi(model, f"web_fetch で {url} を読んで答えて。{q} 日本語で 1〜2 行で。", d)
            ok = bool(r["answer"].strip()) and all(re.search(x, r["answer"], re.I) for x in rx)
            rows.append({"model": model, "n": qi + 1, "rep": rep, "ok_regex": ok, "seconds": r["seconds"], "timed_out": r["timed_out"],
                         "tools": r["tools"], "empty": not r["answer"].strip(), "answer": r["answer"][:400]})
            print(model, f"n{qi + 1} r{rep}", "OK " if ok else "NG ", f"{r['seconds']}s", len(r["tools"]), "tools |", r["answer"][:90].replace("\n", " "), flush=True)
    return rows

def score():
    rows = []
    for model in ("lfm25",):
        for qi in range(8):
            for rep in (1, 2):
                p = os.path.join(OUT, "ak2", f"{model}-n{qi + 1}-r{rep}", "done.json")
                if not os.path.exists(p): continue
                r = json.load(open(p)); rx = ak.AK2_Q[qi][2]
                rows.append({"model": model, "n": qi + 1, "rep": rep, "ok_regex": bool(r["answer"].strip()) and all(re.search(x, r["answer"], re.I) for x in rx),
                             "empty": not r["answer"].strip(), "seconds": r["seconds"], "n_tools": len(r["tools"]), "timed_out": r["timed_out"],
                             "non_japanese": bool(r["answer"].strip()) and not re.search(r"[ぁ-んァ-ン]", r["answer"]), "answer": r["answer"][:300]})
    base = [x for x in json.load(open(os.path.join(H, "results", "stage_ak", "ak2.json")))["rows"] if x["cond"] == "base"]
    def s(rs, ok="ok_regex"): return {"n": len(rs), "correct": sum(x[ok] for x in rs), "empty": sum(x.get("empty", not x.get("answer", "").strip()) for x in rs),
                                     "tool_calls_mean": round(sum(x.get("n_tools", len(x.get("tools", []))) for x in rs) / max(1, len(rs)), 1),
                                     "seconds_mean": round(sum(x["seconds"] for x in rs) / max(1, len(rs)), 1), "timeouts": sum(bool(x.get("timed_out")) for x in rs),
                                     "non_japanese": sum(bool(x.get("answer", "").strip()) and not re.search(r"[ぁ-んァ-ン]", x.get("answer", "")) for x in rs)}
    summ = {"lfm3_ak_base": s(base), "lfm25": s(rows)}
    wan_runs = {}
    for f in sorted(os.listdir(os.path.join(OUT, "wan"))) if os.path.isdir(os.path.join(OUT, "wan")) else []:
        p = os.path.join(OUT, "wan", f, "done.json")
        if os.path.exists(p): r = json.load(open(p)); wan_runs[f] = {"seconds": r["seconds"], "n_tools": len(r["tools"]), "timed_out": r["timed_out"], "chars": len(r["answer"])}
    json.dump({"ak2_rows": rows, "summary": summ, "wan": wan_runs, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "al.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summ, "wan": wan_runs}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    os.makedirs(OUT, exist_ok=True)
    if what == "lfm25": wan("lfm25"); eight("lfm25"); score()
    elif what == "lfm3wan": wan("lfm3"); score()
    elif what == "score": score()
    else: print("Use: stage_al.py lfm25|lfm3wan|score"); sys.exit(2)
