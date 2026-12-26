#!/usr/bin/env python3
# Stage CF (PLAN.md): pages that passed d1's page choice, without d1's numbers, for a blind Opus judge; split into parts of at most ~130k characters (topics are not split).
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cf/build_judge_input.py  -> results/stage_cf/judge_input.json, judge_parts.json
import json, os
H = os.path.dirname(os.path.abspath(__file__)); out = []; parts = [[]]; size = 0
for t in json.load(open(os.path.join(H, "topics.json"), encoding="utf-8")):
    i = t["id"]; f = os.path.join(H, i, "run.json")
    if not os.path.exists(f): print(i, "no run.json"); continue
    r = json.load(open(f, encoding="utf-8")); pages = sorted(p["n"] for p in r["pages"] if p["out"] is None)  # by n, not by probability
    if not pages: print(i, "0 pages passed"); continue
    d = os.path.join(H, i, "pages"); chars = sum(len(open(os.path.join(d, f"{n:02d}.txt"), encoding="utf-8").read()) for n in pages)
    out.append({"id": i, "request": r["request"], "pages_dir": d, "pages": pages})
    if parts[-1] and size + chars > 130000: parts.append([]); size = 0
    parts[-1].append(i); size += chars; print(i, len(pages), "pages", chars, "chars")
json.dump(out, open(os.path.join(H, "judge_input.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(parts, open(os.path.join(H, "judge_parts.json"), "w"), indent=1); print(len(parts), "parts", parts, sum(len(t["pages"]) for t in out), "pages")
