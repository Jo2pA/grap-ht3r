#!/usr/bin/env python3
# Stage CD (PLAN.md): pages that passed d1's page choice, without d1's numbers, for blind Opus judges.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cd/build_judge_input.py  -> results/stage_cd/judge_input.json
import json, os
H = os.path.dirname(os.path.abspath(__file__)); out = []
for i in "C1 C2 C3 C4 C5 C6 C7 C8".split():
    f = os.path.join(H, i, "run.json")
    if not os.path.exists(f): print(i, "no run.json"); continue
    r = json.load(open(f, encoding="utf-8"))
    out.append({"id": i, "request": r["request"], "pages_dir": os.path.join(H, i, "pages"), "pages": sorted(p["n"] for p in r["pages"] if p["out"] is None)})  # sorted by n, not by probability
    print(i, len(out[-1]["pages"]), "pages to judge")
json.dump(out, open(os.path.join(H, "judge_input.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
