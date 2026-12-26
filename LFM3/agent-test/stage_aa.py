# Stage AA: JSON value lookup on real files (progress.json, e83_summary.json), base lfm_run vs json_tool=True. Criteria in PLAN.md (fixed before running).
# Rerun: thinking server running (-c 32768 --reasoning on), then  python3 -I stage_aa.py [label]
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H; LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_aa"
WS = os.path.join(H, "stage_aa_ws")
nc = lambda a: a.replace(",", "").replace("_", "").replace(" ", "")
CASES = [
    ("J1", "docs/progress.json の updated の値は？", lambda a: "2026-10-13T21:30" in a or "2026-10-13 21:30" in a),
    ("J2", "docs/progress.json で id が resident6 の項目の status は？", lambda a: "not_met" in a),
    ("J3", "docs/progress.json の groups それぞれに、items はいくつある？", lambda a: bool(re.search(r"charter[^\n]{0,80}?(?<!\d)9(?!\d)", a, re.I) and re.search(r"gates[^\n]{0,80}?(?<!\d)3(?!\d)", a, re.I))),
    ("J4", "docs/progress.json の項目のうち、status が partial のものはいくつ？", lambda a: bool(re.search(r"(?<!\d)4(?!\d)", a[-300:]))),
    ("J5", "results/e83_summary.json の classified の band の値は？", lambda a: "runtime_boundary_256_passes" in a),
    ("J6", "results/e83_summary.json にある 3 つの leg の P_leg をすべて挙げて。", lambda a: all(x in nc(a) for x in ("5736109672", "5756246088", "5744957440"))),
    ("J7", "results/e83_summary.json で、margin_to_6e9 がいちばん小さい leg はどれ？", lambda a: bool(re.search(r"leg\W{0,3}2(?!\d)|legs\[1\]|2\s*番|(?<!\d)2(?!\d)\s*つ目", a[-300:], re.I)) and "243753912" in nc(a) or bool(re.search(r"\bleg\W{0,3}2(?!\d)", a[-200:], re.I))),
]
before = lfm_run.snapshot(WS)
rows = []
for name, q, check in CASES:
    for k in (1, 2):
        for cond in (("base", "tool") if k == 1 else ("tool", "base")):
            r = lfm_run.solve(q, WS, os.path.join(H, "results", LABEL, f"{name}_{cond}_{k}"), json_tool=(cond == "tool"))
            ok = bool(check(r["answer"]))
            rows.append({"case": name, "cond": cond, "run": k, "correct": ok, **r})
            print(name, cond, k, "correct" if ok else "WRONG", r["kind"], r["status"], r["seconds"], f"calls={r['n_tool_calls']}", " ".join(r["tools"])[:60],
                  [x[:60] for x in r["reasons"]], repr(r["answer"][-90:]), flush=True)
changed = [k for k in set(before) | set(lfm_run.snapshot(WS)) if before.get(k) != lfm_run.snapshot(WS).get(k)]
c = lambda cond: sum(1 for r in rows if r["cond"] == cond and r["correct"])
summary = {"stage": LABEL, "base": f"{c('base')}/14", "tool": f"{c('tool')}/14", "files_changed": changed,
           "outside": sum(1 for r in rows if any("outside" in x for x in r["reasons"])), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(H, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
