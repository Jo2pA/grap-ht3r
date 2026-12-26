#!/usr/bin/env python3
# Stage BW (PLAN.md), W3: on the saved stage BU runs, what is lost when the loop stops at 8 kept pages?
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bw/w3_stop_check.py  -> results/stage_bw/w3.json
# Uses stage BU's run.json (page order = search rank order) and judge.json (Opus page relevance).
import json, os
H = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(os.path.dirname(H), "stage_bu"); rows = []
for i in ["T1", "T2", "T3", "N1", "N2"]:
    run = json.load(open(os.path.join(BU, i, "run.json"), encoding="utf-8")); rel = {e["n"]: e["page_relevant"] for e in json.load(open(os.path.join(BU, i, "judge.json"), encoding="utf-8"))["entries"]}
    kept = [p["n"] for p in run["pages"] if p.get("out") is None and (p["names"] or p["sentences"])]
    cut = kept[:8]; stop_after = cut[-1] if len(kept) >= 8 else None
    skipped = [p["n"] for p in run["pages"] if stop_after and p["n"] > stop_after]
    rows.append({"id": i, "kept": len(kept), "relevant": sum(rel[n] for n in kept), "kept_w3": len(cut), "relevant_w3": sum(rel[n] for n in cut),
                 "pages_not_read": skipped, "lost_kept_pages": [n for n in kept if n not in cut]})
    print(rows[-1])
json.dump(rows, open(os.path.join(H, "w3.json"), "w"), indent=1)
