#!/usr/bin/env python3
# Stage CA (PLAN.md): can d1's recorded numbers separate kept pages judged not relevant (12) from relevant ones (19)?
# Saved records only:  cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ca/page_gate_ca.py  -> results/stage_ca/summary.json
import json, os
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H); rows = []; aligned = True
for i in "T1 T2 T3 N1 N2".split():
    run = json.load(open(os.path.join(R, "stage_bu", i, "run.json"), encoding="utf-8"))
    rel = {e["n"]: bool(e["page_relevant"]) for e in json.load(open(os.path.join(R, "stage_bu", i, "judge.json"), encoding="utf-8"))["entries"]}
    calls = [json.loads(l)["answers"]["page"] for l in open(os.path.join(R, "stage_bu", i, "d1_calls.jsonl"), encoding="utf-8") if json.loads(l)["questions"] == ["page"]]
    pgs = [p for p in run["pages"] if "page_choice" in p]
    if len(pgs) != len(calls) or any(p["page_choice"] != c.get("choice") for p, c in zip(pgs, calls)): aligned = False; print("NOT ALIGNED", i, len(pgs), len(calls)); continue
    for p, c in zip(pgs, calls):
        rows.append({"id": i, "n": p["n"], "kept": p["n"] in rel, "relevant": rel.get(p["n"]), "p_explains": (c.get("probabilities") or {}).get("explains_request", float("nan")),
                     "search_p": p.get("search_p") or 0, "out": p.get("out"), "url": p["url"][:55]})
# values are kept unrounded so that ties at 3 decimals do not decide the line
kept = [r for r in rows if r["kept"]]; res = {"aligned": aligned, "kept": len(kept)}
for key in ("p_explains", "search_p"):
    best = None; bad = [r[key] for r in kept if not r["relevant"]]; good = [r[key] for r in kept if r["relevant"]]
    auc = sum((g > b) + 0.5 * (g == b) for g in good for b in bad) / (len(good) * len(bad))
    for t in sorted({r[key] for r in kept}):  # drop pages with value < t
        d, l = sum(b < t for b in bad), sum(g < t for g in good)
        if l <= 2 and (best is None or d > best[1]): best = (t, d, l)
    res[key] = {"auc": round(auc, 3), "best_line_losing_at_most_2": {"threshold": best[0], "dropped_not_relevant": best[1], "lost_relevant": best[2]},
                "not_relevant_sorted": sorted(bad), "relevant_sorted": sorted(good), "pass": best[1] >= 8}
    print(key, res[key])
res["rows"] = rows; json.dump(res, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
