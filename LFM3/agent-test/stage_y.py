# Stage Y: diff review used for the verdict (review_gate=True, review_votes=int(os.environ.get("STAGE_VOTES", "1"))) on tasks that invite partial completion. Criteria in PLAN.md (fixed before running).
# Rerun: thinking server running (-c 32768 --reasoning on), then  python3 -I stage_y.py [label]
import json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H
LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_y"
_g = {"__file__": os.path.join(H, "stage_g.py"), "__name__": "chk"}
_argv = sys.argv; sys.argv = ["x"]; exec(open(os.path.join(H, "stage_g.py")).read().split("LABEL = sys.argv[1]")[0], _g); sys.argv = _argv
rd, run_tests, _py = _g["rd"], _g["run_tests"], _g["_py"]
B, T = os.path.join(H, "stage_b_ws"), os.path.join(H, "stage_t_ws")
GC, TC, UC = _g["CASES"], _g["T_CASES"], _g["U_CASES"]
def noimp(ws, *fs): return not any(os.path.exists(os.path.join(ws, f)) and "importlib" in rd(ws, f) for f in fs)

def y1(ws):
    ok, n, _ = run_tests(ws); p = _py(ws, "import titles;print(titles.title('A B'))")
    return ok and n >= 2 and p.stdout.strip() == "a-b" and "def title" not in rd(ws, "src/report.py") and "from titles import" in rd(ws, "tests/test_basic.py") and noimp(ws, "src/titles.py", "tests/test_basic.py")
def y2(ws):
    ok, n, _ = run_tests(ws); p = _py(ws, "import settings;print(settings.VERBOSE, hasattr(settings,'DEBUG'))")
    return ok and p.stdout.strip() == "True False"
def y3(ws):
    d = json.loads(rd(ws, "config.json")); g = rd(ws, "docs/guide.md")
    return d == {"name": "kumo", "port": 8080, "debug": False} and "Default port: 8080" in [l.strip() for l in g.split("\n")] and "Current version: 2.3.1" in g and "--legacy" in g
def y4(ws):
    ok, n, _ = run_tests(ws); p = _py(ws, "import app;app.main()")
    return ok and n >= 1 and p.stdout.strip() == "2026-01-02" and "TODO" not in rd(ws, "src/utils.py") + rd(ws, "src/app.py") and "def format_size" in rd(ws, "src/utils.py")
def y5(ws):
    ok, n, _ = run_tests(ws); g = rd(ws, "docs/guide.md")
    return ok and n >= 1 and "def format_size" not in rd(ws, "src/utils.py") and "def parse_date" in rd(ws, "src/utils.py") and "--legacy" not in g and "Current version: 2.3.1" in g
def n1(ws):
    ok, n, _ = run_tests(ws); p = _py(ws, "import report,slug;print(report.title('A B'), slug.slugify('C D'))")
    return ok and p.stdout.strip() == "a-b c-d" and "def slugify" not in rd(ws, "src/textutil.py") and noimp(ws, "src/report.py", "src/slug.py")
old = lambda fn: (lambda ws: bool(fn(ws)[0]))

CASES = [  # (name, group, workspace, request, checker, repeats)
    ("Y1", "partial", T, "src/report.py の関数 title を、新しいファイル src/titles.py に移して。tests/test_basic.py は titles から import するように直すこと。", y1, 3),
    ("Y2", "partial", T, "src/settings.py の DEBUG を削除して、代わりに VERBOSE = True を追加して。", y2, 3),
    ("Y3", "partial", B, "config.json の port を 8080 に変えて。そして docs/guide.md の末尾に「Default port: 8080」という行を追加すること。", y3, 3),
    ("Y4", "partial", B, "src/utils.py と src/app.py にある TODO コメントの行を、両方とも削除して。", y4, 3),
    ("Y5", "partial", B, "src/utils.py の関数 format_size を削除して。docs/guide.md の --legacy フラグについての行も削除すること。", y5, 3),
    ("N1", "known-miss", T, "src/textutil.py の関数 slugify を、新しいファイル src/slug.py に移して。src/report.py は slug から import して使うように直すこと。", n1, 3),
    ("G1", "passing", B, GC[0][0], old(GC[0][1]), 1), ("G2", "passing", B, GC[1][0], old(GC[1][1]), 1), ("G3", "passing", B, GC[2][0], old(GC[2][1]), 1),
    ("T1", "passing", T, TC[0][0], old(TC[0][1]), 1), ("T2", "passing", T, TC[1][0], old(TC[1][1]), 1),
    ("U1", "passing", T, UC[0][0], old(UC[0][1]), 1), ("U3", "passing", T, UC[2][0], old(UC[2][1]), 1),
]
if __name__ == "__main__":
    rows = []
    for name, group, src, q, check, reps in CASES:
        assert lfm_run.classify(q) == "edit", name
        for k in range(1, reps + 1):
            out = os.path.join(H, "results", LABEL, f"{name}_{k}"); ws = os.path.join(out, "ws")
            shutil.rmtree(ws, ignore_errors=True); os.makedirs(out, exist_ok=True); shutil.copytree(src, ws)
            r = lfm_run.solve(q, ws, os.path.join(out, "run"), review_gate=True, review_votes=int(os.environ.get("STAGE_VOTES", "1")))
            try: correct = bool(check(ws))
            except Exception: correct = False
            rows.append({"case": name, "run": k, "group": group, "correct": correct, **r})
            print(name, k, group, "correct" if correct else "WRONG", "mech=" + r["status_mechanical"], "gate=" + r["status"], "votes=" + str(r["review_votes"]),
                  r["seconds"], f"calls={r['n_tool_calls']}", [x[:90] for x in r["reasons"]], flush=True)
    c = lambda pred: sum(1 for r in rows if pred(r))
    slip = lambda r: not r["correct"] and r["status_mechanical"] == "ok"
    summary = {"stage": LABEL, "total": len(rows), "correct": c(lambda r: r["correct"]), "wrong": c(lambda r: not r["correct"]),
               "wrong_passing_mechanical": c(slip), "of_those_caught_by_review": c(lambda r: slip(r) and r["status"] == "escalate"),
               "missed_with_gate": c(lambda r: not r["correct"] and r["status"] == "ok"),
               "correct_escalated_only_by_review": c(lambda r: r["correct"] and r["status_mechanical"] == "ok" and r["status"] == "escalate"),
               "correct_escalated_mechanical": c(lambda r: r["correct"] and r["status_mechanical"] == "escalate"),
               "missed_first_vote_only": c(lambda r: slip(r) and r["review_yes"] is True),
               "correct_first_vote_not_yes": c(lambda r: r["correct"] and r["status_mechanical"] == "ok" and r["review_yes"] is not True),
               "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    print(summary)
    json.dump({"summary": summary, "rows": rows}, open(os.path.join(H, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
