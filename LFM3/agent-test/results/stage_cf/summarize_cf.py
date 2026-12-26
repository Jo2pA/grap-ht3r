#!/usr/bin/env python3
# Stage CF (PLAN.md): keep the top 5 pages per topic by d1's page-choice probability (K fixed before the run); Q1-Q4 against one blind Opus judge.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cf/summarize_cf.py  -> results/stage_cf/summary.json
import glob, json, os
H = os.path.dirname(os.path.abspath(__file__)); K = 5; jud = {}
for f in sorted(glob.glob(os.path.join(H, "judge_parts", "part_*.json"))):
    for t in json.load(open(f, encoding="utf-8"))["topics"]:
        for p in t["pages"]: assert (t["id"], p["n"]) not in jud; jud[(t["id"], p["n"])] = bool(p["relevant"])
topics = {}; rows = []
for t in json.load(open(os.path.join(H, "topics.json"), encoding="utf-8")):
    i = t["id"]; r = json.load(open(os.path.join(H, i, "run.json"), encoding="utf-8")); outs = [(p["out"] or "passed").split(" ")[0] for p in r["pages"]]
    k = sorted([{"id": i, "n": p["n"], "p": p["p_explains"], "rel": jud[(i, p["n"])], "url": p["url"]} for p in r["pages"] if p["out"] is None], key=lambda x: -x["p"]); rows += k
    top = k[:K]; topics[i] = {"project": t["project"], "key_terms": r["key_terms"], "fetched": len(r["pages"]), "passed": len(k), "missing_key": outs.count("missing"), "no_text": outs.count("no"), "d1_other": outs.count("d1:"),
                              "rel": sum(x["rel"] for x in k), "top": len(top), "top_rel": sum(x["rel"] for x in top), "sec": r["sec"],
                              "sorted": [(round(x["p"], 3), "rel" if x["rel"] else "NOT") for x in k]}
T = [v for v in topics.values() if v["passed"] >= 1]; n = sum(v["passed"] for v in T); rel = sum(v["rel"] for v in T); top = sum(v["top"] for v in T); top_rel = sum(v["top_rel"] for v in T)
res = {"topics_with_pages": len(T), "topics_without_pages": [i for i, v in topics.items() if v["passed"] == 0], "no_cut": f"{rel}/{n}", "no_cut_share": round(rel / n, 3),
       "top5": f"{top_rel}/{top}", "top5_share": round(top_rel / top, 3), "recall": round(top_rel / rel, 3), "topics_rel_but_none_in_top5": [i for i, v in topics.items() if v["rel"] > 0 and v["top_rel"] == 0],
       "topics_top5_rel_le_2": [i for i, v in topics.items() if v["passed"] >= 1 and v["top_rel"] <= 2]}
Q1, Q2, Q3, Q4 = res["top5_share"] >= 0.75, res["top5_share"] - res["no_cut_share"] >= 0.08, res["recall"] >= 0.60, len(res["topics_rel_but_none_in_top5"]) <= 1
res.update(Q1=Q1, Q2=Q2, Q3=Q3, Q4=Q4, verdict="supported" if Q1 and Q2 and Q3 and Q4 else ("withdraw" if not Q2 else "revise"))
for i, v in topics.items(): print(i, {a: b for a, b in v.items() if a not in ("sorted", "project")}); print("    ", v["sorted"])
print(res); res["topics"] = topics; res["rows"] = rows
json.dump(res, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
