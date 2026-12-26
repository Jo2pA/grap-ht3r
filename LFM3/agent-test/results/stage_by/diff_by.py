#!/usr/bin/env python3
# Stage BY: majority-valid sentences that only one condition picked (BV-only vs W4-only), per id.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_by/diff_by.py
import json, os
AT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); R = os.path.join(AT, "results")
for i in "T1 T2 T3 N1 N2".split():
    inp = json.load(open(os.path.join(R, "stage_bx/judge_input", i + ".json"), encoding="utf-8")); v = {}
    for j in "J1 J2 J3".split():
        o = {p["n"]: p["verdicts"] for p in json.load(open(os.path.join(R, "stage_by/judge_output_" + j, i + ".json"), encoding="utf-8"))["pages"]}
        for p in inp["pages"]:
            for s, x in zip(p["sentences"], o[p["n"]]): v.setdefault((p["n"], s), []).append(x)
    S = {c: {(p["n"], s) for p in json.load(open(os.path.join(R, d, i, "run.json"), encoding="utf-8"))["pages"] if p.get("out") is None for s in p["sentences"]}
         for c, d in (("BV", "stage_bv"), ("W4", "stage_bw/W4"))}
    for a, b in (("BV", "W4"), ("W4", "BV")):
        only = S[a] - S[b]; good = [x for x in only if sum(v[x]) >= 2]
        print(i, a + "-only", len(only), "valid", len(good), [(n, s[:50]) for n, s in sorted(good)])
