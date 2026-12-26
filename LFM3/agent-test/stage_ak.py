#!/usr/bin/env python3
# Stage AK (PLAN.md): re-measure after the stage AJ review. Criteria were fixed before running.
#   python3 -I stage_ak.py ak1   SEARCH_CITE=2 (numbers with visible URLs), 6 questions x 2; control = stage AJ1 "base"
#   python3 -I stage_ak.py ak2   new 8 questions x 2 runs x 3 conditions (base / note only / find)
#   python3 -I stage_ak.py ak3   labelled numbers on other inputs (stage AI LTX + LFM), 10 seeds x 2
# Finished runs are kept and skipped on rerun. Results: results/stage_ak/{ak1,ak2,ak3}.json and one folder per run.
import json, os, re, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import answer_check as ac, stage_aj as aj
OUT = os.path.join(H, "results", "stage_ak")

def ak1():
    rows = []
    for qi, q in enumerate(aj.AJ1_Q):
        for rep in (1, 2):
            d = os.path.join(OUT, "ak1", f"cite2-q{qi + 1}-r{rep}")
            r = aj.run_pi(q + aj.AJ1_SUFFIX, d, {"SEARCH_CITE": "2"}, aj.CITE_LINE)
            refs = aj.aj1_refs(d, r["answer"], True)
            rows.append({"cond": "cite2", "q": qi + 1, "rep": rep, "seconds": r["seconds"], "tools": r["tools"], "answered": bool(r["answer"].strip()),
                         **aj.fetch_origin(d), "refs": refs, "n_opened": sum(x["status"] == "opened" for x in refs),
                         "n_seen": sum(x["status"] == "seen" for x in refs), "n_missing": sum(x["status"] == "missing" for x in refs)})
            print("cite2", f"q{qi + 1} r{rep}", f"{r['seconds']}s", rows[-1]["fetches"], "fetch, not shown", rows[-1]["not_shown"], "refs", [(x["ref"][:30], x["status"]) for x in refs], flush=True)
    ctrl = [x for x in json.load(open(os.path.join(H, "results", "stage_aj", "aj1.json"), encoding="utf-8"))["rows"] if x["cond"] == "base"]
    def summ(rs): return {"n": len(rs), "answers_with_missing_ref": sum(x["n_missing"] > 0 for x in rs), "answers_with_opened_ref": sum(x["n_opened"] > 0 for x in rs),
                          "answers_with_only_unopened_refs": sum(x["n_opened"] == 0 and x["n_seen"] > 0 for x in rs), "answers_with_no_ref": sum(not x["refs"] for x in rs),
                          "fetches": sum(x["fetches"] for x in rs), "fetch_url_not_shown": sum(x["not_shown"] for x in rs), "fetch_failed": sum(x["failed"] for x in rs)}
    s = {"control_aj1_base": summ(ctrl), "cite2": summ(rows)}
    json.dump({"rows": rows, "summary": s, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "ak1.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(s, ensure_ascii=False, indent=1))

AK2_Q = [  # (url, question, regexes that must all match the answer)
    ("https://www.sqlite.org/limits.html", "SQLite 3.32.0 より後の版で、SQLITE_MAX_VARIABLE_NUMBER の既定値はいくつか。", [r"32[,]?766"]),
    ("https://www.sqlite.org/limits.html", "式の木の深さの上限（SQLITE_MAX_EXPR_DEPTH）の既定値はいくつか。", [r"(?<![\d,])1[,]?000(?![\d,])"]),
    ("https://docs.ollama.com/faq", "OLLAMA_NUM_PARALLEL の既定値はいくつか。", [r"(?<![\d.\-])1(?![\d.])"]),
    ("https://docs.ollama.com/faq", "Ollama のサーバーに要求が多すぎるとき、何番の HTTP ステータスを返すか。", [r"503"]),
    ("https://peps.python.org/pep-0008/", "docstring やコメントのような長い文章のブロックは、1 行を何文字までにすべきとされているか。", [r"(?<!\d)72(?!\d)"]),
    ("https://docs.python.org/3/library/subprocess.html", "Popen の pipesize 引数の既定値は何か。", [r"-\s?1(?!\d)|−1"]),
    ("https://en.wikipedia.org/wiki/Mount_Everest", "エベレストで初めての冬季登頂を果たした遠征隊を率いた人物は誰か。", [r"Zawada|ザヴァダ|ザワダ"]),
    ("https://docs.python.org/3/library/json.html", "JSONDecodeError の colno などの属性は、Python のどの版で加わったか。", [r"3\.5"]),
]
CONDS = (("base", {}), ("hint", {"SEARCH_FIND": "hint"}), ("find", {"SEARCH_FIND": "1"}))

def ak2():
    rows = []
    for cond, env in CONDS:
        for qi, (url, q, rx) in enumerate(AK2_Q):
            for rep in (1, 2):
                d = os.path.join(OUT, "ak2", f"{cond}-n{qi + 1}-r{rep}")
                r = aj.run_pi(f"web_fetch で {url} を読んで答えて。{q} 日本語で 1〜2 行で。", d, env)
                ok = bool(r["answer"].strip()) and all(re.search(x, r["answer"], re.I) for x in rx)
                try: run = ac.load_run(d)
                except SystemExit: run = {"calls": [], "results": []}
                via = None
                for c, res in zip(run["calls"], run["results"]):
                    if all(re.search(x, res["text"], re.I) for x in rx):
                        via = c["name"] + ("+find" if c["args"].get("find") else ""); break
                rows.append({"cond": cond, "n": qi + 1, "rep": rep, "ok_regex": ok, "truth_first_via": via, "seconds": r["seconds"], "timed_out": r["timed_out"],
                             "tools": r["tools"], "used_find": sum(1 for c in r["calls"] if c["name"] == "web_fetch" and c["args"].get("find")), "answer": r["answer"][:400]})
                print(cond, f"n{qi + 1} r{rep}", "OK " if ok else "NG ", f"{r['seconds']}s", "via", via, "|", r["answer"][:100].replace("\n", " "), flush=True)
    summ = {}
    for cond, _ in CONDS:
        rs = [x for x in rows if x["cond"] == cond]
        summ[cond] = {"n": len(rs), "correct_regex": sum(x["ok_regex"] for x in rs), "correct_via_find": sum(x["ok_regex"] and x["truth_first_via"] == "web_fetch+find" for x in rs),
                      "tool_calls_mean": round(sum(len(x["tools"]) for x in rs) / len(rs), 1), "seconds_mean": round(sum(x["seconds"] for x in rs) / len(rs), 1),
                      "timeouts": sum(x["timed_out"] for x in rs)}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "ak2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

def ak3():
    import model_scout as ms, lfm_summarize as ls
    src = [os.path.join(H, "results", "stage_ai", "ltx.json"), os.path.join(H, "results", "stage_ai", "lfm.json")]
    d3 = os.path.join(OUT, "ak3"); os.makedirs(d3, exist_ok=True)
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
            rows.append({"cond": cond, "seed": seed, "memory_candidates": aj.mem_candidates(text), "chars": len(text)})
            print(cond, seed, len(rows[-1]["memory_candidates"]), "candidates", flush=True)
    summ = {c: {"n": 10, "with_memory_candidates": sum(bool(x["memory_candidates"]) for x in rows if x["cond"] == c)} for c in ("plain", "labels")}
    json.dump({"rows": rows, "summary": summ, "time": time.strftime("%Y-%m-%d %H:%M %Z")}, open(os.path.join(OUT, "ak3.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what in ("ak1", "ak2", "ak3"): os.makedirs(OUT, exist_ok=True); {"ak1": ak1, "ak2": ak2, "ak3": ak3}[what]()
    else: print("Use: stage_ak.py ak1|ak2|ak3"); sys.exit(2)
