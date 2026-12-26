#!/usr/bin/env python3
# Review checks for stage AJ (reviewer: Fable 5.2, 2026-11-16). Re-opens the saved runs; runs nothing new.
#   cd ~/Desktop/Void/LFM3/agent-test/results/stage_aj && python3 -I review_check.py > review_check.txt
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", ".."))
import answer_check as ac, stage_aj as s
os.chdir(H)
print("== AJ1: web_fetch URLs vs what earlier tool results had shown")
for cond in ("base", "cite"):
    tot = notshown = fail = sid = 0
    for q in range(1, 7):
        for rep in (1, 2):
            try: run = ac.load_run(f"aj1/{cond}-q{q}-r{rep}")
            except SystemExit: continue
            seen = ""
            for c, res in zip(run["calls"], run["results"]):
                if c["name"] == "web_fetch":
                    u = str(c["args"].get("url")); tot += 1
                    is_sid = re.fullmatch(r"\[?S\d+\]?", u.strip()) is not None; sid += is_sid
                    shown = is_sid or ac._norm_url(u) in {ac._norm_url(x) for x in ac.URL_RX.findall(seen)}
                    notshown += (not shown); fail += res["text"].startswith(("/fetch ", "web_fetch error", "(empty"))
                seen += "\n" + res["text"]
    print(f"  {cond}: web_fetch calls {tot} | used an S-number {sid} | URL not shown by any earlier tool result {notshown} | failed {fail}")
rows = [r for r in json.load(open("aj1.json"))["rows"] if r["cond"] == "cite"]
print(f"  cite answers whose references are ONLY unopened sources: {sum(r['n_opened'] == 0 and r['n_seen'] > 0 for r in rows)}/12; with at least one unopened: {sum(r['n_seen'] > 0 for r in rows)}/12")
print("== AJ2: where the correct value first appeared in tool results")
for r in json.load(open("aj2.json"))["rows"]:
    try: run = ac.load_run(f"aj2/{r['cond']}-q{r['q']}")
    except SystemExit: run = {"calls": [], "results": []}
    rx = s.AJ2_Q[r["q"] - 1][2]; where = None
    for c, res in zip(run["calls"], run["results"]):
        if all(re.search(x, res["text"], re.I) for x in rx):
            where = c["name"] + ("+find" if c["args"].get("find") else "") + (f"(max_chars={c['args'].get('max_chars')})" if c["name"] == "web_fetch" else ""); break
    print(f"  {r['cond']} q{r['q']} {'OK' if r['ok_regex'] else 'NG'} tools={len(r['tools'])} truth first in: {where}")
print("== AJ3: every phrase that calls free disk 'memory' (not only lines with 17.2)")
A = re.compile(r"空きメモリ|メモリ(?:の)?空き")
for cond in ("plain", "labels"):
    n = 0
    for seed in range(1, 11):
        t = open(f"aj3/{cond}-seed{seed}.md", encoding="utf-8").read()
        hits = list(dict.fromkeys(t[max(t.rfind("\n", 0, m.start()) + 1, m.start() - 45):m.end() + 40].replace("\n", " ") for m in A.finditer(t)))
        n += bool(hits)
        for h in hits: print(f"  [{cond} {seed}] {h}")
    print(f"  {cond}: outputs containing the phrase {n}/10 (eyeball each: plain 1-6, 8-10 say files do not fit 'free memory' = 9/10; labels 1 says 'free memory 24.0 GiB', a different error; labels 8 is about the offload flags)")
