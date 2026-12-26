#!/usr/bin/env python3
# Stage BT (PLAN.md): re-check a sources.md against the saved page texts, separately from research_pipeline.py.
#   python3 -I check_bt.py <out_dir>   -> prints {"facts": n, "not_on_page": n, "misses": [...]}
# Reads only sources.md, run.json (url -> page number) and pages/NN.txt. Plain substring after squeezing spaces (case-insensitive).
import json, os, re, sys
d = os.path.abspath(sys.argv[1]); run = json.load(open(os.path.join(d, "run.json"), encoding="utf-8"))
num = {p["url"]: p["n"] for p in run.get("pages", [])}
sq = lambda s: re.sub(r"\s+", " ", s).strip().lower()
facts, misses, url = 0, [], None
for line in open(os.path.join(d, "sources.md"), encoding="utf-8"):
    line = line.rstrip("\n")
    if line.startswith("## "): url = None
    if line.startswith("- URL: "): url = line[7:].strip()
    if url is None or url not in num: continue
    text = sq(open(os.path.join(d, "pages", f"{num[url]:02d}.txt"), encoding="utf-8").read())
    items = line[len("- 名前: "):].split("、") if line.startswith("- 名前: ") else ([line[3:-1]] if line.startswith("- 「") and line.endswith("」") else [])
    for it in items:
        facts += 1
        if sq(it) not in text: misses.append({"url": url, "item": it})
print(json.dumps({"facts": facts, "not_on_page": len(misses), "misses": misses}, ensure_ascii=False))
