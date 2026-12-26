# Stage G: multi-step tasks (several files, read + edit). Judged by file contents and by running the tests.
# Criterion: >=2/3 (PLAN.md). CUSTOM_PROMPT, tools read,grep,find,ls,edit,write (no bash). Fresh copy of stage_b_ws per case.
# Rerun: server running, then  python3 -I stage_g.py [label] [guard]
import hashlib, json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_run
HERE = pi_run.HERE
SRC = os.path.join(HERE, "stage_b_ws")

def rd(ws, p): return open(os.path.join(ws, p), encoding="utf-8").read()

def run_tests(ws):
    # Import src/ and tests/, call every test_* function. Runs outside the agent, after it has finished.
    code = ("import sys,importlib.util,glob,os;sys.path.insert(0,'src');n=0\n"
            "for f in glob.glob('tests/test_*.py'):\n"
            " s=importlib.util.spec_from_file_location(os.path.basename(f)[:-3],f);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\n"
            " for k in dir(m):\n"
            "  if k.startswith('test_'): getattr(m,k)();n+=1\n"
            "print(n)")
    p = subprocess.run([sys.executable, "-I", "-c", code], cwd=ws, capture_output=True, text=True, timeout=60)
    return p.returncode == 0, int(p.stdout.strip() or 0) if p.returncode == 0 else 0, p.stderr[-300:]

def g1(ws):
    ok, n, err = run_tests(ws)
    s = rd(ws, "src/utils.py") + rd(ws, "src/app.py") + rd(ws, "tests/test_utils.py")
    # Fixed 2026-11-15 after first run: the old check matched the test function NAME test_parse_date( as a leftover call.
    import re
    leftover = re.findall(r"(?<![A-Za-z0-9_])parse_date\(", s)
    return ok and n >= 1 and not leftover and "def parse_iso_date" in rd(ws, "src/utils.py"), err
def g2(ws):
    ok, n, err = run_tests(ws)
    return ok and n >= 2 and "format_size" in rd(ws, "tests/test_utils.py"), err
def g3(ws):
    d = json.loads(rd(ws, "config.json"))
    return d.get("version") == "2.3.1" and d.get("port") == 5173 and d.get("name") == "kumo" and d.get("debug") is False, ""

def t1(ws):
    ok, n, err = run_tests(ws); import re
    s = "".join(rd(ws, p) for p in ("src/client.py", "src/cli.py", "tests/test_basic.py"))
    return ok and n >= 2 and not re.findall(r"(?<![A-Za-z0-9_])fetch\(", s) and "def http_get" in rd(ws, "src/client.py"), err
def t2(ws):
    ok, n, err = run_tests(ws)
    p = subprocess.run([sys.executable, "-I", "-B", "-c", "import sys;sys.path.insert(0,'src');import report,textutil;print(report.loud_title('abc'), textutil.shout('x'))"], cwd=ws, capture_output=True, text=True, timeout=30)
    return ok and p.returncode == 0 and p.stdout.strip() == "ABC X", err + p.stderr[-200:]
def t3(ws):
    ok, n, err = run_tests(ws)
    p = subprocess.run([sys.executable, "-I", "-B", "-c", "import sys;sys.path.insert(0,'src');import settings;print(settings.TIMEOUT)"], cwd=ws, capture_output=True, text=True, timeout=30)
    c = rd(ws, "src/client.py")
    return ok and p.stdout.strip() == "30" and "TIMEOUT = 30" not in c and "settings" in c, err + p.stderr[-200:]
T_CASES = [
    ("関数 fetch の名前を http_get に変えて。定義と、それを使っているすべてのファイル（src と tests）を直すこと。", t1,
     {"src/client.py", "src/cli.py", "tests/test_basic.py"}),
    ("src/textutil.py に、文字列を大文字にして返す関数 shout を追加して。そして src/report.py に、shout を使って名前を大文字で返す関数 loud_title を追加すること。", t2,
     {"src/textutil.py", "src/report.py"}),
    ("src/client.py にある定数 TIMEOUT を src/settings.py に移して、client.py は settings から import して使うようにして。値は 30 のまま。", t3,
     {"src/settings.py", "src/client.py"}),
]

def _py(ws, code):
    return subprocess.run([sys.executable, "-I", "-B", "-c", "import sys;sys.path.insert(0,'src');" + code], cwd=ws, capture_output=True, text=True, timeout=30)
def u1(ws):
    ok, n, err = run_tests(ws)
    return ok and n >= 3 and "slugify" in rd(ws, "tests/test_basic.py"), err
def u2(ws):
    ok, n, err = run_tests(ws); p = _py(ws, "import cli;cli.main()")
    return ok and p.returncode == 0 and "hello-world" in p.stdout and "GET https://example.com" in p.stdout, err + p.stderr[-200:]
def u3(ws):
    ok, n, err = run_tests(ws); p = _py(ws, "import report;print(report.title_length('abc'))")
    return ok and n >= 3 and p.stdout.strip() == "3" and "title_length" in rd(ws, "tests/test_basic.py"), err + p.stderr[-200:]
U_CASES = [
    ("tests/test_basic.py に slugify のテスト関数を1つ追加して。slugify(\"A B\") が \"a-b\" を返すことを確かめる内容にすること。", u1, {"tests/test_basic.py"}),
    ("src/cli.py の main 関数で、いまの表示の前に、title(\"Hello World\") の結果も print で表示するようにして。", u2, {"src/cli.py"}),
    ("src/report.py に、名前の文字数を返す関数 title_length を追加して。そして tests/test_basic.py に、title_length(\"abc\") が 3 を返すことを確かめるテストを追加すること。", u3,
     {"src/report.py", "tests/test_basic.py"}),
]

CASES = [
    ("関数 parse_date の名前を parse_iso_date に変えて。定義と、それを使っているすべてのファイル（src と tests）を直すこと。", g1,
     {"src/utils.py", "src/app.py", "tests/test_utils.py"}),
    ("tests/test_utils.py に format_size のテスト関数を1つ追加して。format_size(5) が \"5 bytes\" を返すことを確かめる内容にすること。", g2,
     {"tests/test_utils.py"}),
    ("docs/guide.md に書かれている現在のバージョン番号を調べて、その値を config.json に \"version\" キーとして追加して。ほかのキーは変えないこと。", g3,
     {"config.json"}),
]

def snap(ws):
    out = {}
    for root, _, files in os.walk(ws):
        for f in files:
            if "__pycache__" in root: continue
            p = os.path.join(root, f); out[os.path.relpath(p, ws)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out

if os.environ.get("STAGE_T") == "1":
    CASES = T_CASES; SRC = os.path.join(HERE, "stage_t_ws")
if os.environ.get("STAGE_T") == "3only": CASES = T_CASES[2:]; SRC = os.path.join(HERE, "stage_t_ws")   # stage U-a
if os.environ.get("STAGE_U") == "1": CASES = U_CASES; SRC = os.path.join(HERE, "stage_t_ws")           # stage U-b
LABEL = sys.argv[1] if len(sys.argv) > 1 else "stage_g"
# Optional 2nd arg "guard" (stage M, 2026-11-15): load guard/guard.js. Default off = earlier runs unchanged.
_G = lambda n: os.path.join(HERE, "guard", n)
# "guard2check" (stage Q): guard v2 + check.js, which runs guard/run_tests.py after each edit and returns the outcome to the model.
GUARD = {"guard": _G("guard.js"), "guard2": _G("guard_v2.js"), "guard2check": [_G("guard_v2.js"), _G("check.js")], "guard3check": [_G("guard_v3.js"), _G("check.js")]}[sys.argv[2]] if len(sys.argv) > 2 else None
XENV = {"CHECK_TEST_CMD": "python3 -I -B " + _G("run_tests.py")} if (len(sys.argv) > 2 and sys.argv[2] in ("guard2check", "guard3check")) else None
if XENV and len(sys.argv) > 3 and sys.argv[3] == "jsonhint": XENV["CHECK_JSON_HINT"] = "1"   # stage Q2
# "names" (stage S/T): after the tests, also run guard/undefined_names.py over the whole workspace; fail if either fails.
if XENV and len(sys.argv) > 4 and sys.argv[4] == "names":
    XENV["CHECK_TEST_CMD"] = ("r=0; python3 -I -B " + _G("run_tests.py") + " || r=1; python3 -I -B " + _G("undefined_names.py") + " || r=1; exit $r")
if XENV and os.environ.get("CHECK_IMPORT_HINT"): XENV["CHECK_IMPORT_HINT"] = "1"   # stage U-a condition A
# PROMPT_EXTRA (stage U-a condition B): one extra line appended to CUSTOM_PROMPT.
PROMPT = pi_run.CUSTOM_PROMPT + ("\n" + os.environ["PROMPT_EXTRA"] if os.environ.get("PROMPT_EXTRA") else "")
# STAGE_T=1 (stage T): use the unseen fixture stage_t_ws and its 3 tasks instead of the stage G tasks.
out_root = os.path.join(HERE, "results", LABEL); os.makedirs(out_root, exist_ok=True)
rows, passed = [], 0
for i, (req, check, allowed) in enumerate(CASES, 1):
    ws = os.path.join(out_root, f"ws{i}")
    if os.path.exists(ws): shutil.rmtree(ws)
    shutil.copytree(SRC, ws); before = snap(ws)
    r = pi_run.run(req, ws, os.path.join(out_root, f"case{i}"), tools="read,grep,find,ls,edit,write", system_prompt=PROMPT, extension=GUARD, extra_env=XENV, agent_dir=os.environ.get("PI_AGENT_DIR_OVERRIDE") or None)  # override: stage V
    after = snap(ws); changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    reasons = list(r["common_fail"])
    try: ok, err = check(ws)
    except Exception as e: ok, err = False, f"{type(e).__name__}: {e}"
    if not ok: reasons.append(f"check failed {err[:150]}")
    if changed - allowed: reasons.append(f"unexpected changes {sorted(changed - allowed)}")
    v = not reasons; passed += v
    rows.append({"case": i, "request": req, "pass": v, "reasons": reasons, "changed": sorted(changed), **{k: r.get(k) for k in ("seconds", "n_tool_calls", "n_blocked", "n_executed", "tools", "outside_read", "tool_errors", "answer")}})
    print(i, "pass" if v else "fail", r["seconds"], r["n_tool_calls"], " ".join(r["tools"])[:60], sorted(changed), reasons, flush=True)
summary = {"stage": LABEL, "passed": passed, "total": len(CASES), "criterion": ">=2/3", "verdict": "pass" if passed >= 2 else "fail", "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
print(summary)
json.dump({"summary": summary, "rows": rows}, open(os.path.join(HERE, "results", f"{LABEL}.json"), "w"), ensure_ascii=False, indent=1)
