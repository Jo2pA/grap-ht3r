#!/usr/bin/env python3
# Stage CE (PLAN.md): keep only the top K pages per topic by d1's page-choice probability; precision / recall over 13 topics (5 old from stage CA rows, 8 new from stage CD rows).
# Saved records only:  cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ce/topk_ce.py  -> results/stage_ce/summary.json
import json, os
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
old = [{"id": r["id"], "p": r["p_explains"], "rel": bool(r["relevant"]), "set": "old"} for r in json.load(open(os.path.join(R, "stage_ca", "summary.json"), encoding="utf-8"))["rows"] if r["kept"]]
new = [{"id": r["id"], "p": r["p"], "rel": bool(r["relevant"]), "set": "new"} for r in json.load(open(os.path.join(R, "stage_cd", "summary.json"), encoding="utf-8"))["rows"]]
rows = old + new; ids = sorted({r["id"] for r in rows}); assert len(rows) == 104, len(rows); out = []
def stat(sel, K):
    kept = tot_rel = kept_rel = empty = 0; by = {}
    for i in ids:
        k = sorted([r for r in rows if r["id"] == i and sel(r)], key=lambda r: -r["p"])
        if not k: continue
        top = k if K is None else k[:K]; a, b, c = len(top), sum(r["rel"] for r in top), sum(r["rel"] for r in k)
        kept += a; kept_rel += b; tot_rel += c; empty += (c > 0 and b == 0); by[i] = f"{b}/{a} (of {c} rel)"
    return {"kept": kept, "kept_rel": kept_rel, "precision": round(kept_rel / kept, 3), "recall": round(kept_rel / tot_rel, 3), "topics_left_without_rel": empty, "by_id": by}
for K in (None, 3, 4, 5, 6, 8):
    r = {"K": K or "no cut", "all": stat(lambda r: True, K), "old": stat(lambda r: r["set"] == "old", K), "new": stat(lambda r: r["set"] == "new", K)}
    a = r["all"]; r["pass"] = K is not None and a["precision"] >= 0.80 and a["recall"] >= 0.60 and a["topics_left_without_rel"] == 0; out.append(r)
    print(r["K"], "all", {k: v for k, v in a.items() if k != "by_id"}, "| old", r["old"]["precision"], r["old"]["recall"], "| new", r["new"]["precision"], r["new"]["recall"], "| pass", r["pass"]); print("    ", a["by_id"])
json.dump(out, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
