#!/usr/bin/env python3
# Stage CD: merge judge_parts/J<k>_<a-d>.json into judge_output_J<k>.json and check every listed page is judged once.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cd/merge_judges.py
import json, os
H = os.path.dirname(os.path.abspath(__file__)); want = {t["id"]: t["pages"] for t in json.load(open(os.path.join(H, "judge_input.json"), encoding="utf-8"))}
for j in ("J1", "J2", "J3"):
    ts = [t for part in "abcd" for t in json.load(open(os.path.join(H, "judge_parts", f"{j}_{part}.json"), encoding="utf-8"))["topics"]]
    got = {t["id"]: [p["n"] for p in t["pages"]] for t in ts}; assert got == want, (j, {i: (got.get(i), want[i]) for i in want if got.get(i) != want[i]})
    json.dump({"topics": ts}, open(os.path.join(H, f"judge_output_{j}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(j, "ok", sum(len(v) for v in got.values()), "pages")
