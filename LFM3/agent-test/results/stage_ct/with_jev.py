#!/usr/bin/env python3
# After stage CT (record only, computed from saved answers; nothing is sent): Jev alone, LFM3 x3 alone, and combinations, on the same 48 edits.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ct/with_jev.py
import json, os
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
rows = [r for r in json.load(open(os.path.join(ROOT, "results", "stage_cr", "jev_judge.json")))["rows"] if r["mech"] == "ok"]
def load(f):
    by = {}
    for l in open(os.path.join(H, f), encoding="utf-8"):
        d = json.loads(l); by.setdefault(d["i"], {})[d["slot"]] = d["yes"] is True
    return by
def tally(passed):
    return sum((not r["correct"]) and passed(i, r) for i, r in enumerate(rows)), sum(r["correct"] and not passed(i, r) for i, r in enumerate(rows))
print("method -> (missed of 9, false_escalate of 39)")
print("Jev alone (deterministic)", tally(lambda i, r: r["jev_pass"]))
for name, f in (("round 1", "calls.jsonl"), ("round 2", "calls_r2.jsonl")):
    by = load(f)
    print(name, "LFM x3", tally(lambda i, r: all(by[i][k] for k in ("A1", "A2", "A3"))),
          "| LFM x1", tally(lambda i, r: by[i]["A1"]),
          "| Jev + LFM x1 (either stops)", tally(lambda i, r: r["jev_pass"] and by[i]["A1"]),
          "| Jev + LFM x3 (either stops)", tally(lambda i, r: r["jev_pass"] and all(by[i][k] for k in ("A1", "A2", "A3"))))
