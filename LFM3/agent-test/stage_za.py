# Stage Z-a: ask the diff reviewer repeatedly about the fixed diffs that stage Y produced (wrong x10, correct x5 per distinct diff). Record only.
# Rerun: thinking server running, then  python3 -I stage_za.py
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H
rows = json.load(open(os.path.join(H, "results", "stage_y.json")))["rows"]
seen, out = {}, []
for r in rows:
    key = (r["case"], r["diff"])
    if key not in seen: seen[key] = r
for (case, diff), r in seen.items():
    n = 5 if r["correct"] else 10
    req = next(q for name, g, src, q, chk, reps in __import__("stage_y").CASES if name == case)
    votes = [lfm_run.review(req, diff) for _ in range(n)]
    no = sum(1 for v in votes if v[0] is False); unk = sum(1 for v in votes if v[0] is None)
    out.append({"case": case, "from_run": r["run"], "correct": r["correct"], "asks": n, "no": no, "unreadable": unk, "texts": [v[1][:200] for v in votes], "diff": diff})
    print(case, f"(run {r['run']})", "correct" if r["correct"] else "WRONG", f"NO {no}/{n}", f"unreadable {unk}", flush=True)
s = lambda ok: (sum(o["no"] + o["unreadable"] for o in out if o["correct"] == ok), sum(o["asks"] for o in out if o["correct"] == ok))
summary = {"stage": "stage_za", "wrong_not_yes": "%d/%d" % s(False), "correct_not_yes": "%d/%d" % s(True), "distinct_diffs": len(out), "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": out}, open(os.path.join(H, "results", "stage_za.json"), "w"), ensure_ascii=False, indent=1)
