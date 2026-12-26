#!/usr/bin/env python3
# Stage CT, after the run (record only, not part of the pre-set verdict): how much the A/B result depends on which draw of Q1 is used.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ct/sensitivity.py
import json, os, itertools
H = os.path.dirname(os.path.abspath(__file__)); by = {}
for l in open(os.path.join(H, "calls.jsonl"), encoding="utf-8"):
    d = json.loads(l); by.setdefault(d["i"], {})[d["slot"]] = d
def tally(slots):
    p = lambda s: all(s[k]["yes"] is True for k in slots)
    return sum((not s["A1"]["correct"]) and p(s) for s in by.values()), sum(s["A1"]["correct"] and not p(s) for s in by.values())
print("slots -> (missed, false_escalate)")
for slots in (["A1", "A2", "A3"], ["A1", "B2", "B3"], ["A2", "B2", "B3"], ["A3", "B2", "B3"], ["A1", "A2"], ["A1", "A3"], ["A2", "A3"], ["A1", "B2"], ["A2", "B2"], ["A3", "B2"], ["B2", "B3"]):
    print("+".join(slots), tally(slots))
