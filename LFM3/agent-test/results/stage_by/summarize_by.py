#!/usr/bin/env python3
# Stage BY (PLAN.md): 3 blind Opus judges (J1-J3) on stage BX's input; majority vote per sentence, BV vs W4.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_by/summarize_by.py  -> results/stage_by/summary.json
import json, os
AT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); R = os.path.join(AT, "results")
J = ["J1", "J2", "J3"]; conds = {"BV": "stage_bv", "W4": "stage_bw/W4"}; IDS = "T1 T2 T3 N1 N2".split()
verd = {}  # (id, n, sentence) -> [bool per judge]
for i in IDS:
    inp = json.load(open(os.path.join(R, "stage_bx/judge_input", i + ".json"), encoding="utf-8"))
    for j in J:
        out = {p["n"]: p["verdicts"] for p in json.load(open(os.path.join(R, "stage_by", "judge_output_" + j, i + ".json"), encoding="utf-8"))["pages"]}
        for p in inp["pages"]:
            assert len(out[p["n"]]) == len(p["sentences"]), (j, i, p["n"])
            for s, v in zip(p["sentences"], out[p["n"]]): verd.setdefault((i, p["n"], s), []).append(bool(v))
res = {}
for c, d in conds.items():
    r = {"total": 0, "majority": 0, **{j: 0 for j in J}, "by_id": {}}
    for i in IDS:
        run = json.load(open(os.path.join(R, d, i, "run.json"), encoding="utf-8"))
        ss = [(i, p["n"], s) for p in run["pages"] if p.get("out") is None for s in p["sentences"]]
        m = sum(sum(verd[x]) >= 2 for x in ss); r["by_id"][i] = f"{m}/{len(ss)}"; r["total"] += len(ss); r["majority"] += m
        for k, j in enumerate(J): r[j] += sum(verd[x][k] for x in ss)
    res[c] = r
allv = list(verd.values())
res["agreement_all3"] = f"{sum(len(set(v)) == 1 for v in allv)}/{len(allv)}"
res["pass"] = res["W4"]["majority"] >= res["BV"]["majority"]
for k, v in res.items(): print(k, v)
json.dump(res, open(os.path.join(R, "stage_by", "summary.json"), "w"), indent=1)
