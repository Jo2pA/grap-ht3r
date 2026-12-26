#!/usr/bin/env python3
# Stage CD, after the fact (not part of the pre-registered verdict): within-topic AUC of d1's page-choice probability against the judges' majority.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cd/posthoc_auc.py
import json, os
rows = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "summary.json"), encoding="utf-8"))["rows"]; W = T = 0
for i in sorted({r["id"] for r in rows}):
    g = [r["p"] for r in rows if r["id"] == i and r["relevant"]]; b = [r["p"] for r in rows if r["id"] == i and not r["relevant"]]
    if not g or not b: print(i, "n/a", len(g), len(b)); continue
    w = sum((x > y) + 0.5 * (x == y) for x in g for y in b); W += w; T += len(g) * len(b); print(i, "auc", round(w / (len(g) * len(b)), 2), "rel", len(g), "not", len(b))
print("pooled within-topic pairs", round(W / T, 3), T)
