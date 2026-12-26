#!/usr/bin/env python3
# Stage CC (PLAN.md): per-topic range of the page-choice threshold t (drop pages with p < t) that minimizes errors
# (kept not-relevant + dropped relevant), in 3 scales: absolute, distance below the topic's top p, distance from the topic's median p; plus the largest gap.
# Saved records only:  cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cc/thresholds_cc.py  -> results/stage_cc/summary.json   (reads results/stage_ca/summary.json rows)
import json, os, statistics
H = os.path.dirname(os.path.abspath(__file__)); rows = json.load(open(os.path.join(os.path.dirname(H), "stage_ca", "summary.json"), encoding="utf-8"))["rows"]
out = {}
for i in "T1 T2 T3 N1 N2".split():
    k = sorted([x for x in rows if x["id"] == i and x["kept"]], key=lambda x: x["p_explains"]); ps = [x["p_explains"] for x in k]
    cuts = [(0.5, ps[0])] + [(ps[j], ps[j + 1]) for j in range(len(ps) - 1)] + [(ps[-1], 1.0)]  # t in (lo, hi] drops exactly the pages with p <= lo
    err = [sum(1 for x in k if (x["p_explains"] <= lo) == bool(x["relevant"])) for lo, hi in cuts]; m = min(err)
    best = [c for c, e in zip(cuts, err) if e == m]; lo, hi = best[0][0], best[-1][1]; contiguous = all(best[j][1] == best[j + 1][0] for j in range(len(best) - 1))
    gaps = [(ps[j + 1] - ps[j], ps[j], ps[j + 1]) for j in range(len(ps) - 1)]; g = max(gaps) if gaps else None; top, med = ps[-1], statistics.median(ps)
    out[i] = {"pages": len(ps), "relevant": sum(bool(x["relevant"]) for x in k), "min_errors": m, "t_range": [round(lo, 3), round(hi, 3)], "contiguous": contiguous,
              "below_top_range": [round(top - hi, 3), round(top - lo, 3)], "from_median_range": [round(lo - med, 3), round(hi - med, 3)], "top": round(top, 3), "median": round(med, 3),
              "largest_gap": None if not g else {"size": round(g[0], 3), "between": [round(g[1], 3), round(g[2], 3)], "inside_t_range": lo <= g[1] and g[2] <= hi},
              "sorted": [(round(x["p_explains"], 3), "rel" if x["relevant"] else "NOT") for x in k]}
    print(i, {a: b for a, b in out[i].items() if a != "sorted"}); print("   ", out[i]["sorted"])
def overlap(key, ids):
    lo = max(out[i][key][0] for i in ids); hi = min(out[i][key][1] for i in ids); return [round(lo, 3), round(hi, 3)] if lo < hi else None
A = list(out); B = [i for i in A if i != "T2"]
out["overlap"] = {k: {"all5": overlap(k, A), "without_T2": overlap(k, B)} for k in ("t_range", "below_top_range", "from_median_range")}
print(out["overlap"]); json.dump(out, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
