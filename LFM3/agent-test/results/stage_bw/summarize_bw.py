#!/usr/bin/env python3
# Stage BW (PLAN.md): sentence validity of stage BV, W1, W2 under the same blind judge, plus time of the sentence step.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bw/summarize_bw.py  -> results/stage_bw/summary.json
import json, os
AT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); R = os.path.join(AT, "results")
conds = {"BV": ("stage_bv", "stage_bv_sec"), "W1": ("stage_bw/W1", "stage_bw_sec"), "W2": ("stage_bw/W2", "stage_bw_sec")}
out = {c: {"valid": 0, "total": 0, "sec": 0.0, "by_id": {}} for c in conds}
for i in "T1 T2 T3 N1 N2".split():
    inp = json.load(open(os.path.join(R, "stage_bw/judge_input", i + ".json"), encoding="utf-8")); jud = json.load(open(os.path.join(R, "stage_bw/judge_output", i + ".json"), encoding="utf-8"))
    v = {}
    for a, b in zip(inp["pages"], sorted(jud["pages"], key=lambda e: e["n"])):
        assert a["n"] == b["n"] and len(a["sentences"]) == len(b["verdicts"]), (i, a["n"])
        for s, ok in zip(a["sentences"], b["verdicts"]): v[(a["n"], s)] = bool(ok)
    for c, (d, k) in conds.items():
        r = json.load(open(os.path.join(R, d, i, "run.json"), encoding="utf-8"))
        ss = [(p["n"], s) for p in r["pages"] if p.get("out") is None for s in p["sentences"]]; ok = sum(v[x] for x in ss)
        out[c]["valid"] += ok; out[c]["total"] += len(ss); out[c]["sec"] += r[k]; out[c]["by_id"][i] = f"{ok}/{len(ss)}"
for c in out: out[c]["ratio"] = round(out[c]["valid"] / out[c]["total"], 3); out[c]["sec"] = round(out[c]["sec"], 1); print(c, out[c])
json.dump(out, open(os.path.join(R, "stage_bw", "summary.json"), "w"), indent=1)
