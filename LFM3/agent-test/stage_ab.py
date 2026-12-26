# Stage AB: JSON lookup + arithmetic on real files. cond "json" = solve(json_tool=True) (stage AA's best), "calc" = + calc tool. Criteria in PLAN.md.
# Rerun: thinking server running (-c 32768 --reasoning on), then  python3 -I stage_ab.py [label]
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H; LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_ab"
WS = os.path.join(H, "stage_aa_ws")
def nums(a): return [float(x) for x in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", a.replace(",", "").replace(" ", "").replace("_", ""))]
def has_all(*want, tol=0.051):
    return lambda a: all(any(abs(n - w) <= tol for n in nums(a)) for w in want)
def k4(a):
    neg = re.search(r"一致しない|一致していない|合わない|not match|does not match|doesn't match|mismatch|不一致|❌|False", a, re.I)
    pos = re.search(r"一致|match|equal|same|合って|✅|True", a, re.I)
    return bool(pos) and not neg
CASES = [
    ("K1", "results/e83_summary.json にある 3 つの leg の P_leg を、それぞれ 1e6 で割った MB の値（小数 1 桁）で答えて。", has_all(5736.1, 5756.2, 5745.0)),
    ("K2", "results/e83_summary.json の 3 つの leg の P_leg の平均を、1e6 で割った MB の値（小数 1 桁）で答えて。", has_all(5745.8)),
    ("K3", "results/e83_summary.json で、P_leg のいちばん大きい leg といちばん小さい leg の差を、1e6 で割った MB の値（小数 1 桁）で答えて。", has_all(20.1)),
    ("K4", "results/e83_summary.json の各 leg について、6e9 から P_leg を引いた値が margin_to_6e9 と一致するか、3 つとも確かめて。", k4),
    ("K5", "results/e83_summary.json で leg が 1 の leg の http_wall（4 つ）の合計を、秒で小数 1 桁で答えて。", has_all(346.6)),
    ("K6", "results/e83_summary.json の leg 2 について、4 つのリクエストそれぞれの tok/s（completion_tokens ÷ http_wall）を出してから、その平均を小数 2 桁で答えて。", has_all(2.95, tol=0.006)),
    ("K7", "docs/progress.json の項目のうち、status が met のものは全体の何 % ？", has_all(25, tol=0.05)),
]
for n, q, _ in CASES: assert lfm_run.classify(q) != "edit", n
before = lfm_run.snapshot(WS); rows = []
for name, q, check in CASES:
    for k in (1, 2):
        for cond in (("json", "calc") if k == 1 else ("calc", "json")):
            r = lfm_run.solve(q, WS, os.path.join(H, "results", LABEL, f"{name}_{cond}_{k}"), json_tool=True, calc_tool=(cond == "calc"))
            ok = bool(check(r["answer"]))
            rows.append({"case": name, "cond": cond, "run": k, "correct": ok, **r})
            print(name, cond, k, "correct" if ok else "WRONG", r["kind"], r["status"], r["seconds"], f"calls={r['n_tool_calls']}", " ".join(r["tools"])[:70],
                  [x[:60] for x in r["reasons"]], repr(r["answer"][-100:]), flush=True)
after = lfm_run.snapshot(WS)
c = lambda cond: sum(1 for r in rows if r["cond"] == cond and r["correct"])
summary = {"stage": LABEL, "json": f"{c('json')}/14", "calc": f"{c('calc')}/14", "files_changed": [k for k in set(before) | set(after) if before.get(k) != after.get(k)],
           "outside": sum(1 for r in rows if any("outside" in x for x in r["reasons"])),
           "ok_but_wrong": {cd: sum(1 for r in rows if r["cond"] == cd and r["status"] == "ok" and not r["correct"]) for cd in ("json", "calc")},
           "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(H, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
