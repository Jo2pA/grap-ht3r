#!/usr/bin/env python3
# Stage AJ (PLAN.md): three tool changes, each compared alone against today's tools. Criteria were fixed before running.
#   python3 -I stage_aj.py aj1     source numbers (SEARCH_CITE=1)          6 questions x 2 runs x 2 conditions
#   python3 -I stage_aj.py aj2     find inside a page (SEARCH_FIND=1)      8 questions x 1 run  x 2 conditions
#   python3 -I stage_aj.py aj3     labelled numbers in model_scout output  10 seeds x 2 conditions (LFM3 summaries, no Pi)
#   python3 -I stage_aj.py score   recompute the tables from saved runs
# Needs LFM3 on 8082 (../server_agent.sh) and, for aj1/aj2, the search stack (zsh ../search/search.sh start).
# Finished runs are kept and skipped on rerun. Results: results/stage_aj/{aj1,aj2,aj3}.json and one folder per run.
import glob, json, os, re, subprocess, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import answer_check as ac
OUT = os.path.join(H, "results", "stage_aj"); WS = os.path.join(OUT, "ws")
ROOT = os.path.dirname(H)
EXT = [os.path.join(H, "guard", "guard_piui.js"), os.path.join(ROOT, "search", "pi", "search_tools.js")]
TOOLS = "read,grep,find,ls,web_search,web_fetch,wiki_search,wiki_read"
CITE_LINE = "- When you use what web_search, web_fetch or wiki_read returned, cite it as [S1], [S2] (the source numbers the tools show). Never write URLs yourself."

def system_prompt():
    p = os.path.join(OUT, "system_prompt.txt")
    if not os.path.exists(p):  # the prompt PiUI gives LFM3, taken from app.mjs so the conditions match PiUI
        js = "import('" + os.path.join(os.path.dirname(ROOT), "PiUI", "app.mjs") + "').then(m=>{process.stdout.write(m.MODEL_CHOICES.lfm3.systemPrompt);process.exit(0)})"
        open(p, "w", encoding="utf-8").write(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout)
    return open(p, encoding="utf-8").read()

def run_pi(prompt, out_dir, env_extra=None, prompt_extra=None, timeout=300):
    done = os.path.join(out_dir, "done.json")
    if os.path.exists(done): return json.load(open(done))
    os.makedirs(out_dir, exist_ok=True); os.makedirs(WS, exist_ok=True)
    sp = system_prompt() + ("\n" + prompt_extra if prompt_extra else "")
    cmd = ["pi", "-p", "--mode", "json", "--provider", "lfm3-local", "--model", "LFM3-1.7B", "--tools", TOOLS,
           "--no-mcp", "--no-extensions", "--no-skills", "--no-prompt-templates", "--session-dir", out_dir]
    for e in EXT: cmd += ["-e", e]
    cmd += ["--system-prompt", sp, prompt]
    env = dict(os.environ, PI_CODING_AGENT_DIR=os.path.join(H, "results", "pi-agent-v"), PI_OFFLINE="1", PI_SKIP_VERSION_CHECK="1", PI_TELEMETRY="0",
               PATH="/opt/homebrew/bin:" + os.environ.get("PATH", ""), GUARD_LOG=os.path.join(out_dir, "guard.jsonl"),
               SEARCH_SOURCES_LOG=os.path.join(out_dir, "sources.jsonl"), **(env_extra or {}))
    for k in ("SEARCH_CITE", "SEARCH_FIND"):
        if k not in (env_extra or {}): env.pop(k, None)
    t = time.time(); timed_out = False
    try:
        p = subprocess.run(cmd, cwd=WS, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        stdout, rc = p.stdout, p.returncode; open(os.path.join(out_dir, "err.txt"), "w").write(p.stderr)
    except subprocess.TimeoutExpired as e:
        timed_out = True; rc = None; stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
    with open(os.path.join(out_dir, "events.jsonl"), "w", encoding="utf-8") as f:   # the shape answer_check reads
        for line in stdout.splitlines():
            try: f.write(json.dumps({"record": json.loads(line)}, ensure_ascii=False) + "\n")
            except ValueError: pass
    try: run = ac.load_run(out_dir)
    except SystemExit: run = {"question": prompt, "answer": "", "calls": [], "results": []}
    r = {"prompt": prompt, "seconds": round(time.time() - t, 1), "rc": rc, "timed_out": timed_out, "answer": run["answer"],
         "tools": [c["name"] for c in run["calls"]], "calls": [{"name": c["name"], "args": c["args"]} for c in run["calls"]]}
    json.dump(r, open(done, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return r

# ---------------- AJ1 ----------------
AJ1_Q = [
    "llama.cpp の llama-server で、プロンプトのキャッシュを無効にするオプションは何か。",
    "Tailscale の Funnel と Serve の違いは何か。",
    "SearXNG の limiter は何をする機能か。",
    "trafilatura は何をする Python ライブラリか。",
    "Wan2.2 の TI2V-5B はどんなモデルか。",
    "GGUF は何のためのファイル形式か。",
]
AJ1_SUFFIX = " Web で調べて、日本語で 3 行以内で、出典を付けて答えて。"

def aj1_refs(out_dir, answer, cite):
    """Each reference in the answer -> opened / seen / missing."""
    refs = []
    try: results = ac.load_run(out_dir)["results"]
    except SystemExit: results = []
    for u in ac.check_urls(answer, results):
        refs.append({"ref": u["url"], "kind": "url", "status": {"fetched": "opened", "seen": "seen"}.get(u["status"], "missing")})
    if cite:
        src = {}
        p = os.path.join(out_dir, "sources.jsonl")
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                s = json.loads(line); src[s["n"]] = s
        for n in dict.fromkeys(int(x) for x in re.findall(r"\[S(\d+)\]", answer)):
            s = src.get(n)
            refs.append({"ref": f"S{n}", "kind": "id", "url": s and s["ref"], "status": "missing" if not s else "opened" if s["opened"] else "seen"})
    return refs

def fetch_origin(out_dir):
    """R5 (review 2026-11-16): for each web_fetch, was the URL shown by an earlier tool result (or an S-number)? did it fail?"""
    try: run = ac.load_run(out_dir)
    except SystemExit: return {"fetches": 0, "not_shown": 0, "failed": 0}
    seen, n, ns, fl = "", 0, 0, 0
    for c, res in zip(run["calls"], run["results"]):
        if c["name"] == "web_fetch":
            u = str(c["args"].get("url")); n += 1
            shown = re.fullmatch(r"\[?S\d+\]?", u.strip()) is not None or ac._norm_url(u) in {ac._norm_url(x) for x in ac.URL_RX.findall(seen)}
            ns += (not shown); fl += res["text"].startswith(("/fetch ", "web_fetch error", "(empty"))
        seen += "\n" + res["text"]
    return {"fetches": n, "not_shown": ns, "failed": fl}

def aj1():
    rows = []
    for cond, env, extra in (("base", {}, None), ("cite", {"SEARCH_CITE": "1"}, CITE_LINE)):
        for qi, q in enumerate(AJ1_Q):
            for rep in (1, 2):
                d = os.path.join(OUT, "aj1", f"{cond}-q{qi + 1}-r{rep}")
                r = run_pi(q + AJ1_SUFFIX, d, env, extra)
                refs = aj1_refs(d, r["answer"], cond == "cite")
                rows.append({"cond": cond, "q": qi + 1, "rep": rep, "seconds": r["seconds"], "tools": r["tools"], "answered": bool(r["answer"].strip()), **fetch_origin(d),
                             "refs": refs, "n_opened": sum(x["status"] == "opened" for x in refs), "n_seen": sum(x["status"] == "seen" for x in refs),
                             "n_missing": sum(x["status"] == "missing" for x in refs), "raw_urls": sum(x["kind"] == "url" for x in refs)})
                print(cond, f"q{qi + 1} r{rep}", f"{r['seconds']}s", "refs", [(x["ref"][:40], x["status"]) for x in refs], flush=True)
    summ = {}
    for cond in ("base", "cite"):
        rs = [x for x in rows if x["cond"] == cond]
        summ[cond] = {"n": len(rs), "answers_with_missing_ref": sum(x["n_missing"] > 0 for x in rs), "answers_with_opened_ref": sum(x["n_opened"] > 0 for x in rs),
                      "answers_with_no_ref": sum(not x["refs"] for x in rs), "answers_with_seen_only_ref": sum(x["n_seen"] > 0 for x in rs),
                      "answers_with_only_unopened_refs": sum(x["n_opened"] == 0 and x["n_seen"] > 0 for x in rs),
                      "fetches": sum(x["fetches"] for x in rs), "fetch_url_not_shown": sum(x["not_shown"] for x in rs), "fetch_failed": sum(x["failed"] for x in rs),
                      "no_answer": sum(not x["answered"] for x in rs), "raw_urls_total": sum(x["raw_urls"] for x in rs),
                      "refs_total": sum(len(x["refs"]) for x in rs), "tool_calls_mean": round(sum(len(x["tools"]) for x in rs) / max(1, len(rs)), 1)}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "aj1.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

# ---------------- AJ2 ----------------
AJ2_Q = [  # (url, question, regexes that must all match the answer)
    ("https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B", "TI2V-5B を動かすコマンドは、最低何 GB の VRAM の GPU で動くと書いてあるか。", [r"24\s*GB"]),
    ("https://tailscale.com/kb/1223/funnel", "Funnel が待ち受けできるポート番号をすべて挙げて。", [r"\b443\b", r"8443", r"10000"]),
    ("https://en.wikipedia.org/wiki/Llama.cpp", "llama.cpp の開発が始まったのは何年何月か。", [r"March 2023|2023\s*年\s*3\s*月"]),
    ("https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md", "--port オプションの既定値は何か。", [r"9931"]),
    ("https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md", "--timeout オプションの既定値は何秒か。", [r"3600"]),
    ("https://huggingface.co/LiquidAI/LFM3-1.7B", "速度の測定で、LFM3-1.7B 以外のモデルに使った llama.cpp のリリース番号は何か。", [r"b11744"]),
    ("https://ja.wikipedia.org/wiki/富士山", "富士山の日最低気温の記録は何℃で、何年の記録か。", [r"38\.0", r"1981"]),
    ("https://docs.python.org/3/library/urllib.parse.html", "quote() の safe 引数の既定値は何か。", [r"['\"`「『]\s*/\s*['\"`」』]|スラッシュ|slash"]),
]

def aj2():
    rows = []
    for cond, env in (("base", {}), ("find", {"SEARCH_FIND": "1"})):
        for qi, (url, q, rx) in enumerate(AJ2_Q):
            d = os.path.join(OUT, "aj2", f"{cond}-q{qi + 1}")
            r = run_pi(f"web_fetch で {url} を読んで答えて。{q} 日本語で 1〜2 行で。", d, env)
            ok = bool(r["answer"].strip()) and all(re.search(x, r["answer"], re.I) for x in rx)
            used_find = sum(1 for c in r["calls"] if c["name"] == "web_fetch" and c["args"].get("find"))
            rows.append({"cond": cond, "q": qi + 1, "ok_regex": ok, "seconds": r["seconds"], "tools": r["tools"], "used_find": used_find,
                         "max_chars": [c["args"].get("max_chars") for c in r["calls"] if c["name"] == "web_fetch"], "answer": r["answer"][:400]})
            print(cond, f"q{qi + 1}", "OK " if ok else "NG ", f"{r['seconds']}s", r["tools"], "find x", used_find, "|", r["answer"][:110].replace("\n", " "), flush=True)
    summ = {c: {"correct_regex": sum(x["ok_regex"] for x in rows if x["cond"] == c), "n": sum(x["cond"] == c for x in rows),
                "tool_calls_mean": round(sum(len(x["tools"]) for x in rows if x["cond"] == c) / 8, 1), "seconds_mean": round(sum(x["seconds"] for x in rows if x["cond"] == c) / 8, 1),
                "questions_using_find": sum(x["used_find"] > 0 for x in rows if x["cond"] == c)} for c in ("base", "find")}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "aj2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

# ---------------- AJ3 ----------------
# R4 (review 2026-11-16): candidates for "free disk called memory" anywhere in the text, with or without the number.
# These are candidates for eyeballing, not verdicts: the eyeball count in PLAN.md is the result.
MEM_CAND = re.compile(r"空きメモリ|メモリ(?:の)?空き|(?:RAM|メモリ)[^。\n]{0,25}(?:入らない|収まらない|入る|収まる|超え|上回|圧迫|不足|足りない)")
def mem_candidates(text):
    return list(dict.fromkeys(text[max(text.rfind("\n", 0, m.start()) + 1, m.start() - 60):m.end() + 50].replace("\n", " ") for m in MEM_CAND.finditer(text)))
E1 = re.compile(r"(空き|free)\s*メモリ[^\n]{0,25}17\.2|メモリ(の)?空き[^\n]{0,25}17\.2|17\.2\s*Gi?B[^\n。、]{0,8}(の)?(空き)?メモリ")
E2 = re.compile(r"\d(?:\.\d+)?\s*(?:B|billion)\s*GB|パラメータ[^\n。]{0,15}\d(?:\.\d+)?\s*GB")

def aj3():
    import model_scout as ms, lfm_summarize as ls
    src = [os.path.expanduser("~/Desktop/Void/PiUI/scouts/2026-11-16T02-40-06-261Z-Wan.json"),
           os.path.expanduser("~/Desktop/Void/PiUI/scouts/2026-11-16T02-43-11-483Z-HunyuanVideo.json")]
    d3 = os.path.join(OUT, "aj3"); os.makedirs(d3, exist_ok=True)
    rows = []
    for cond, labels in (("plain", False), ("labels", True)):
        docs = []
        for p in src:
            name = os.path.basename(p)[:-5] + ".md"; md = ms.to_markdown(json.load(open(p, encoding="utf-8")), labels=labels)
            open(os.path.join(d3, f"input-{cond}-{name}"), "w", encoding="utf-8").write(md); docs.append(f"=== {name} ===\n{md}")
        prompt = ls.PROMPT.format(date="2026-11-16", docs="\n\n".join(docs))
        for seed in range(1, 11):
            out = os.path.join(d3, f"{cond}-seed{seed}.md")
            if not os.path.exists(out):
                d = ls.call({"messages": [{"role": "user", "content": prompt}], "max_tokens": 4000, "temperature": 0.2, "seed": seed,
                             "chat_template_kwargs": {"enable_thinking": False}})
                open(out, "w", encoding="utf-8").write(d["choices"][0]["message"].get("content") or "")
            text = open(out, encoding="utf-8").read()
            lines172 = [l.strip() for l in text.splitlines() if "17.2" in l]
            rows.append({"cond": cond, "seed": seed, "e1": bool(E1.search(text)), "e2": bool(E2.search(text)), "lines_17_2": lines172, "chars": len(text),
                         "memory_candidates": mem_candidates(text)})
            print(cond, seed, "E1" if rows[-1]["e1"] else "  ", "E2" if rows[-1]["e2"] else "  ", len(text), flush=True)
    summ = {c: {"n": 10, "with_error_regex": sum((x["e1"] or x["e2"]) for x in rows if x["cond"] == c), "e1": sum(x["e1"] for x in rows if x["cond"] == c),
                "with_memory_candidates": sum(bool(x["memory_candidates"]) for x in rows if x["cond"] == c),
                "e2": sum(x["e2"] for x in rows if x["cond"] == c)} for c in ("plain", "labels")}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "aj3.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what in ("aj1", "aj2", "aj3"): {"aj1": aj1, "aj2": aj2, "aj3": aj3}[what]()
    elif what == "score": aj1(); aj2(); aj3()   # finished runs are reused, so this only recomputes
    else: print(__doc__ or "Use: stage_aj.py aj1|aj2|aj3|score"); sys.exit(2)
