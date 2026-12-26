#!/usr/bin/env python3
# Stage BZ (PLAN.md): share of the sentence step's d1 calls and of invalid sentences that comes from pages judged not relevant.
# Saved records only (no d1, no LFM3):  cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bz/count_bz.py  -> results/stage_bz/summary.json
#   relevance: stage_bu/<id>/judge.json page_relevant (Opus); validity: stage BY majority of J1-J3; calls: recounted from candidate sentences, checked against d1_calls.jsonl.
import json, math, os, sys
H = os.path.dirname(os.path.abspath(__file__)); AT = os.path.dirname(os.path.dirname(H)); R = os.path.join(AT, "results"); sys.path.insert(0, AT)
import research_pipeline_v2 as v
IDS = "T1 T2 T3 N1 N2".split(); rows = []; tot = {True: {"pages": 0, "cand": 0, "calls": 0, "sents": 0, "invalid": 0}, False: {"pages": 0, "cand": 0, "calls": 0, "sents": 0, "invalid": 0}}
check = {}
for i in IDS:
    run = json.load(open(os.path.join(R, "stage_bv", i, "run.json"), encoding="utf-8"))
    rel = {e["n"]: bool(e["page_relevant"]) for e in json.load(open(os.path.join(R, "stage_bu", i, "judge.json"), encoding="utf-8"))["entries"]}
    inp = json.load(open(os.path.join(R, "stage_bx/judge_input", i + ".json"), encoding="utf-8")); verd = {}
    for j in "J1 J2 J3".split():
        o = {p["n"]: p["verdicts"] for p in json.load(open(os.path.join(R, "stage_by/judge_output_" + j, i + ".json"), encoding="utf-8"))["pages"]}
        for p in inp["pages"]:
            for s, x in zip(p["sentences"], o[p["n"]]): verd.setdefault((p["n"], s), []).append(bool(x))
    logged = sum(1 for _ in open(os.path.join(R, "stage_bv", i, "d1_calls.jsonl"), encoding="utf-8")); mine = 0
    for p in run["pages"]:
        if p.get("out") is not None: continue
        cand = len(v.sentences(open(os.path.join(R, "stage_bu", i, "pages", f"{p['n']:02d}.txt"), encoding="utf-8").read()))
        calls = math.ceil(cand / v.SENT_BATCH); mine += calls
        inv = sum(sum(verd[(p["n"], s)]) < 2 for s in p["sentences"]); t = tot[rel[p["n"]]]
        t["pages"] += 1; t["cand"] += cand; t["calls"] += calls; t["sents"] += len(p["sentences"]); t["invalid"] += inv
        rows.append({"id": i, "n": p["n"], "relevant": rel[p["n"]], "cand": cand, "calls": calls, "sents": len(p["sentences"]), "invalid": inv, "url": p["url"][:60]})
    check[i] = {"logged": logged, "recount": mine}
for r in rows: print(r)
allc = sum(t["calls"] for t in tot.values()); alli = sum(t["invalid"] for t in tot.values())
out = {"relevant": tot[True], "not_relevant": tot[False], "calls_check": check, "calls_match": all(c["logged"] == c["recount"] for c in check.values()),
       "A_share_calls_not_relevant": round(tot[False]["calls"] / allc, 3), "B_share_invalid_from_not_relevant": round(tot[False]["invalid"] / alli, 3), "rows": rows}
print({k: x for k, x in out.items() if k != "rows"})
json.dump(out, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
