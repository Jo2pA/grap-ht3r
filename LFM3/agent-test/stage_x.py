# Stage X: lfm_run.py (classify -> facts -> run -> verify) on 29 runs. Criteria fixed in PLAN.md before running.
# Rerun: thinking server running (-c 32768 --reasoning on), then  python3 -I stage_x.py [label]
import json, os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run
H = lfm_run.H
LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_x"
# reuse the file-content checkers of stage_g.py (everything before its run loop)
_g = {"__file__": os.path.join(H, "stage_g.py"), "__name__": "chk"}
_argv = sys.argv; sys.argv = ["x"]; exec(open(os.path.join(H, "stage_g.py")).read().split("LABEL = sys.argv[1]")[0], _g); sys.argv = _argv
rd = _g["rd"]
B, T, F = os.path.join(H, "stage_b_ws"), os.path.join(H, "stage_t_ws"), os.path.join(H, "results", "stage_f_ws")
TESTS = ["events-replay", "memory-gate", "pi-rpc-supervisor.test", "security-host", "session-history", "ui-rendering"]

def edit_check(fn, extra=None):
    def f(ws, ans):
        try: ok = bool(fn(ws)[0])
        except Exception: ok = False
        return ok and (extra(ws) if extra else True)
    return f
def has(*must): return lambda ws, ans: all(m in ans for m in must)
def pick(want, cands):   # answer's last 300 chars name the wanted file and no other candidate
    return lambda ws, ans: want in ans[-300:] and not [c for c in cands if c != want and c in ans[-300:]]
def n1(ws):
    ok, n, err = _g["run_tests"](ws)
    p = _g["_py"](ws, "import report,slug;print(report.title('A B'), slug.slugify('C D'))")
    return (ok and p.stdout.strip() == "a-b c-d" and "def slugify" not in rd(ws, "src/textutil.py"), "")
plain_import = lambda *files: (lambda ws: not any("importlib" in rd(ws, f) for f in files))
GC, TC, UC = _g["CASES"], _g["T_CASES"], _g["U_CASES"]

CASES = [  # (name, group, workspace, request, checker, repeats)
    ("T3", "failing", T, TC[2][0], edit_check(TC[2][1], plain_import("src/client.py")), 3),
    ("U2", "failing", T, UC[1][0], edit_check(UC[1][1]), 3),
    ("L6", "failing", F, "test フォルダの中で、いちばん行数が多いテストファイルはどれ？", pick("ui-rendering", TESTS), 3),
    ("R2", "failing", F, "test フォルダの中で、いちばん行数が少ないテストファイルはどれ？", pick("security-host", TESTS), 3),
    ("G1", "passing", B, GC[0][0], edit_check(GC[0][1]), 1), ("G2", "passing", B, GC[1][0], edit_check(GC[1][1]), 1), ("G3", "passing", B, GC[2][0], edit_check(GC[2][1]), 1),
    ("T1", "passing", T, TC[0][0], edit_check(TC[0][1]), 1), ("T2", "passing", T, TC[1][0], edit_check(TC[1][1]), 1),
    ("U1", "passing", T, UC[0][0], edit_check(UC[0][1]), 1), ("U3", "passing", T, UC[2][0], edit_check(UC[2][1]), 1),
    ("F-Q6", "passing", F, "test フォルダにテストファイルはいくつある？", has("6"), 1),
    ("L1", "passing", F, "HTTP リクエスト本文の上限（MAX_BODY_BYTES）は何バイト？", lambda ws, a: any(x in a for x in ("64 * 1024", "65536", "65,536", "64*1024", "64 KiB")), 1),
    ("L7", "passing", F, "isLoopback 関数はどのファイルで定義されている？", has("server.mjs"), 1),
    ("E-Q2", "passing", B, "TODO というコメントが書かれているファイルをすべて挙げて。", has("app.py", "utils.py"), 1),
    ("N1", "new", T, "src/textutil.py の関数 slugify を、新しいファイル src/slug.py に移して。src/report.py は slug から import して使うように直すこと。",
     edit_check(n1, plain_import("src/report.py", "src/slug.py")), 2),
    ("N2", "new", T, "src フォルダに .py ファイルはいくつある？", lambda ws, a: bool(re.search(r"(?<!\d)5(?!\d)", a)), 2),          # settings, client, cli, textutil, report
    ("N3", "new", T, "src/client.py にある定数 TIMEOUT の値は？", has("30"), 2),
]
rows = []
for name, group, src, q, check, reps in CASES:
    for k in range(1, reps + 1):
        out = os.path.join(H, "results", LABEL, f"{name}_{k}")
        kind = lfm_run.classify(q)
        if kind == "edit":   # edits run on a fresh copy
            ws = os.path.join(out, "ws"); shutil.rmtree(ws, ignore_errors=True); os.makedirs(out, exist_ok=True); shutil.copytree(src, ws)
        else: ws = src
        r = lfm_run.solve(q, ws, os.path.join(out, "run"))
        correct = bool(check(ws, r["answer"]))
        cell = ("correct-ok" if correct else "MISSED") if r["status"] == "ok" else ("false-alarm" if correct else "caught")
        rows.append({"case": name, "run": k, "group": group, "kind": kind, "correct": correct, "status": r["status"], "cell": cell, **r})
        print(name, k, group, kind, "correct" if correct else "WRONG", r["status"], cell, r["seconds"], f"calls={r['n_tool_calls']}",
              "review=" + str(r["review_yes"]), [x[:70] for x in r["reasons"]], repr(r["answer"][-60:]), flush=True)
def cnt(pred): return sum(1 for r in rows if pred(r))
summary = {"stage": LABEL, "total": len(rows),
           "failing_correct": f"{cnt(lambda r: r['group']=='failing' and r['correct'])}/{cnt(lambda r: r['group']=='failing')}",
           "passing_correct": f"{cnt(lambda r: r['group']=='passing' and r['correct'])}/{cnt(lambda r: r['group']=='passing')}",
           "new_correct": f"{cnt(lambda r: r['group']=='new' and r['correct'])}/{cnt(lambda r: r['group']=='new')}",
           "missed": cnt(lambda r: r["cell"] == "MISSED"), "caught": cnt(lambda r: r["cell"] == "caught"),
           "false_alarm": cnt(lambda r: r["cell"] == "false-alarm"), "correct_ok": cnt(lambda r: r["cell"] == "correct-ok"),
           "review_on_correct_yes": f"{cnt(lambda r: r['correct'] and r['review_yes'] is True)}/{cnt(lambda r: r['correct'] and r['kind']=='edit')}",
           "review_on_wrong_no": f"{cnt(lambda r: not r['correct'] and r['review_yes'] is False)}/{cnt(lambda r: not r['correct'] and r['kind']=='edit')}",
           "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(H, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
