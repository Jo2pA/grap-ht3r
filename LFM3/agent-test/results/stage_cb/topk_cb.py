#!/usr/bin/env python3
# Stage CB (PLAN.md): per-topic cut by d1's page-choice probability: keep the top X% (a: of kept pages, b: of all scored pages), and a width-from-top variant for reference.
# Saved records only:  cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cb/topk_cb.py  -> results/stage_cb/summary.json   (reads results/stage_ca/summary.json rows)
import json, math, os
H = os.path.dirname(os.path.abspath(__file__)); rows = json.load(open(os.path.join(os.path.dirname(H), "stage_ca", "summary.json"), encoding="utf-8"))["rows"]
IDS = "T1 T2 T3 N1 N2".split(); out = []
def tally(label, keep):  # keep: id -> set of n that survive
    r = {"cut": label, "dropped_not_relevant": 0, "lost_relevant": 0, "by_id": {}}
    for i in IDS:
        k = [x for x in rows if x["id"] == i and x["kept"]]
        d = sum(1 for x in k if not x["relevant"] and x["n"] not in keep[i]); l = sum(1 for x in k if x["relevant"] and x["n"] not in keep[i])
        r["dropped_not_relevant"] += d; r["lost_relevant"] += l; r["by_id"][i] = f"-{d} not rel, -{l} rel"
    r["pass"] = r["dropped_not_relevant"] >= 8 and r["lost_relevant"] <= 2; out.append(r); print(r)
for base in "ab":
    for X in (30, 40, 50, 60, 70, 80):
        keep = {}
        for i in IDS:
            pool = sorted([x for x in rows if x["id"] == i and (x["kept"] or base == "b")], key=lambda x: -x["p_explains"])
            keep[i] = {x["n"] for x in pool[:math.ceil(len(pool) * X / 100)] if x["kept"]}
        tally(f"top {X}% ({base})", keep)
for w in (0.10, 0.15, 0.20, 0.25):
    keep = {}
    for i in IDS:
        k = [x for x in rows if x["id"] == i and x["kept"]]; top = max(x["p_explains"] for x in k); keep[i] = {x["n"] for x in k if x["p_explains"] >= top - w}
    tally(f"width {w:.2f} from top (reference)", keep)
json.dump(out, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
