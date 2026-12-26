#!/usr/bin/env python3
# Stage CD (PLAN.md): groups by median M and top P of d1's page-choice probability; predictions P1-P3 against the majority of 3 blind Opus judges.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cd/summarize_cd.py  -> results/stage_cd/summary.json
import json, os, statistics
H = os.path.dirname(os.path.abspath(__file__)); J = ["J1", "J2", "J3"]; rows = []; topics = {}
jud = {j: {(t["id"], p["n"]): bool(p["relevant"]) for t in json.load(open(os.path.join(H, f"judge_output_{j}.json"), encoding="utf-8"))["topics"] for p in t["pages"]} for j in J}
for t in json.load(open(os.path.join(H, "judge_input.json"), encoding="utf-8")):
    i = t["id"]; r = json.load(open(os.path.join(H, i, "run.json"), encoding="utf-8")); k = []
    for p in r["pages"]:
        if p["out"] is None:
            votes = [jud[j][(i, p["n"])] for j in J]; k.append({"id": i, "n": p["n"], "p": p["p_explains"], "relevant": sum(votes) >= 2, "votes": votes, "url": p["url"][:60]})
    rows += k; ps = [x["p"] for x in k]
    if len(k) < 3: topics[i] = {"group": "few", "pages": len(k), "relevant": sum(x["relevant"] for x in k), "search_sec": r["search_sec"], "sec": r["sec"]}; continue
    M, P = statistics.median(ps), max(ps); g = "A" if M >= 0.70 else ("B" if P >= 0.75 else "C")
    for x in k: x["dropped"] = g == "B" and x["p"] < P - 0.10
    topics[i] = {"group": g, "M": round(M, 3), "P": round(P, 3), "pages": len(k), "relevant": sum(x["relevant"] for x in k),
                 "err_no_cut": sum(not x["relevant"] for x in k), "err_rule": sum((not x["relevant"]) != x["dropped"] for x in k), "lost_relevant": sum(x["relevant"] and x["dropped"] for x in k),
                 "search_sec": r["search_sec"], "sec": r["sec"], "sorted": [(round(x["p"], 3), "rel" if x["relevant"] else "NOT") for x in sorted(k, key=lambda x: x["p"])]}
def pool(gs): t = [v for v in topics.values() if v["group"] in gs]; n = sum(v["pages"] for v in t); r = sum(v["relevant"] for v in t); return {"topics": len(t), "pages": n, "relevant": r, "share": round(r / n, 3) if n else None}
A, BC = pool("A"), pool("BC"); g = [v for v in topics.values() if v["group"] in "ABC"]
e0, e1, lost = sum(v["err_no_cut"] for v in g), sum(v["err_rule"] for v in g), sum(v["lost_relevant"] for v in g)
res = {"topics": topics, "A": A, "BC": BC, "err_no_cut": e0, "err_rule": e1, "lost_relevant": lost, "agreement_all3": f"{sum(len(set(x['votes'])) == 1 for x in rows)}/{len(rows)}"}
if A["topics"] < 2 or BC["topics"] < 2: res["verdict"] = "hold (too few topics in a group)"
else:
    P1, P2, P3 = A["share"] >= 0.75, BC["share"] <= 0.50, e1 < e0 and lost <= 2; res.update(P1=P1, P2=P2, P3=P3)
    res["verdict"] = "supported" if P1 and P2 and P3 else ("revise" if P1 and P2 else "withdraw")
for i, v in topics.items(): print(i, v)
print({k: v for k, v in res.items() if k != "topics"}); res["rows"] = rows
json.dump(res, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
