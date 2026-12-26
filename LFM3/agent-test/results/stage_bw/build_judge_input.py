#!/usr/bin/env python3
# Stage BW (PLAN.md): union of the sentences picked by stage BV, W1 and W2 per page, without labels, for one blind Opus judge.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bw/build_judge_input.py  -> results/stage_bw/judge_input/<id>.json
import json, os
AT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); R = os.path.join(AT, "results")
for i in "T1 T2 T3 N1 N2".split():
    runs = [json.load(open(os.path.join(R, d, i, "run.json"), encoding="utf-8")) for d in ("stage_bv", "stage_bw/W1", "stage_bw/W2")]; pages = {}
    for r in runs:
        for p in r["pages"]:
            if p.get("out") is None and p["sentences"]:
                e = pages.setdefault(p["n"], {"n": p["n"], "url": p["url"], "sentences": []})
                e["sentences"] += [s for s in p["sentences"] if s not in e["sentences"]]
    os.makedirs(os.path.join(R, "stage_bw", "judge_input"), exist_ok=True)
    json.dump({"request": runs[0]["request"], "pages_dir": os.path.join(R, "stage_bu", i, "pages"), "pages": sorted(pages.values(), key=lambda e: e["n"])},
              open(os.path.join(R, "stage_bw", "judge_input", i + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
