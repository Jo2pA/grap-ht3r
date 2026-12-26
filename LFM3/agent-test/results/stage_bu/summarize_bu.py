#!/usr/bin/env python3
# Stage BU (PLAN.md): totals against the fixed criteria, from */judge.json (Opus), check_bt.py and gate.json.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_bu/summarize_bu.py  -> results/stage_bu/summary.json
import json, os, subprocess
H = os.path.dirname(os.path.abspath(__file__)); AT = os.path.dirname(os.path.dirname(H))
rows, tot = [], {"names_valid": 0, "names_total": 0, "sents_valid": 0, "sents_total": 0}
for i in ["T1", "T2", "T3", "N1", "N2"]:
    d = os.path.join(H, i); j = json.load(open(os.path.join(d, "judge.json"), encoding="utf-8"))
    nv = sum(v for e in j["entries"] for v in e["names"].values()); nt = sum(len(e["names"]) for e in j["entries"])
    sv = sum(v for e in j["entries"] for v in e["sentences"]); st = sum(len(e["sentences"]) for e in j["entries"])
    rel = sum(e["page_relevant"] for e in j["entries"])
    c = json.loads(subprocess.run(["python3", "-I", os.path.join(AT, "check_bt.py"), d], capture_output=True, text=True).stdout)
    run = json.load(open(os.path.join(d, "run.json"), encoding="utf-8"))
    rows.append({"id": i, "kept": len(j["entries"]), "relevant": rel, "pass_8": rel >= 8, "facts": c["facts"], "not_on_page": c["not_on_page"],
                 "names": f"{nv}/{nt}", "sents": f"{sv}/{st}", "sec": run["sec"], "candidates": run.get("candidates")})
    tot["names_valid"] += nv; tot["names_total"] += nt; tot["sents_valid"] += sv; tot["sents_total"] += st
g = json.load(open(os.path.join(H, "gate.json"), encoding="utf-8"))["summary"]
out = {"rows": rows, "totals": tot, "names_ratio": round(tot["names_valid"] / max(1, tot["names_total"]), 3),
       "sents_ratio": round(tot["sents_valid"] / max(1, tot["sents_total"]), 3), "bt_names_ratio": round(62 / 130, 3), "bt_sents_ratio": round(12 / 39, 3), "gate": g}
for r in rows: print(r)
print({k: v for k, v in out.items() if k != "rows"})
json.dump(out, open(os.path.join(H, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
