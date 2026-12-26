"""段階HY の合否判定（2026-12-19、Claude（Opus 5.5）が回す前に固定）。check_xr.py・check_hx.py と同じ形（既存のテストが通る・
元にあるファイルを allowed の外で変えていない・課題ごとの確かめ PROBES）で、題材が shelf（段階DY の fixture）。
使い方: python3 -I check_hy.py <task_id> <作業フォルダ>
"""
import json, os, shutil, subprocess, sys, tempfile, textwrap
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_xr"))
import check_xr  # noqa: E402  （changed_files・check_dy を借りる）
FX = {"shelf": os.path.join(RES, "stage_dy", "fixture")}
TASKS = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks_hy.json")))["tasks"]}
PRE = textwrap.dedent('''
import json, os, subprocess, sys, shutil, tempfile
WS = os.getcwd()
def data():
    from shelf import store; return store.load(os.path.join(WS, "books.json"))
def run(*args, cwd=None):
    return subprocess.run([sys.executable, "-B", "-m", "shelf.cli", *args], cwd=cwd or WS, capture_output=True, text=True, timeout=30)
def cli(*args, cwd=None):
    r = run(*args, cwd=cwd); assert r.returncode == 0, ("cli exit", args, r.returncode, r.stderr[-300:]); return r.stdout
def tmp_copy():
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(WS, d, ignore=shutil.ignore_patterns("__pycache__", ".luna", ".pi")); return d
def tmp_file(name): return os.path.join(tempfile.mkdtemp(), name)
ORIG_LIST = "4 books, average year 1974\\n- A Wizard of Earthsea (Ursula K. Le Guin, 1968)\\n- Kindred (Octavia E. Butler, 1979)\\n- The Left Hand of Dar... (Ursula K. Le Guin, 1969)\\n- The Name of the Rose (Umberto Eco, 1980)"
''')
PROBES = {
 "Y-1": '''
from shelf import store
assert len(store.find_by_author(data(), "ursula k. le guin")) == 2
assert len(store.find_by_author(data(), "Umberto Eco")) == 1
out = cli("author", "ursula k. le guin").strip()
assert out == "2 books, average year 1968\\n- A Wizard of Earthsea (Ursula K. Le Guin, 1968)\\n- The Left Hand of Dar... (Ursula K. Le Guin, 1969)", out
r = run("author", "Nobody")
assert r.returncode == 1 and r.stdout.strip() == "no books", (r.returncode, r.stdout, r.stderr[-200:])
assert cli("list").strip() == ORIG_LIST
''',
 "Y-2": '''
from shelf.textutil import parse_year
assert parse_year("1965") == 1965 and parse_year(" 800 ") == 800 and type(parse_year("1965")) is int
for bad in ("19x5", "", "12345", "-5", "1.5"):
    try:
        parse_year(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("parse_year accepted " + repr(bad))
d = tmp_copy(); p = os.path.join(d, "books.json")
assert cli("add", "Dune", "Frank Herbert", "1965", cwd=d).strip() == "added"
last = json.load(open(p))[-1]; assert last["year"] == 1965 and type(last["year"]) is int, last
assert "- Dune (Frank Herbert, 1965)" in cli("list", cwd=d), cli("list", cwd=d)
before = open(p, "rb").read(); r = run("add", "X", "Y", "abc", cwd=d)
assert r.returncode == 2 and r.stdout.strip() == "year must be a number", (r.returncode, r.stdout, r.stderr[-200:])
assert open(p, "rb").read() == before, "bad year must not save"
assert cli("list").strip() == ORIG_LIST
''',
 "Y-3": '''
from shelf.report import summary
bs = sorted(data(), key=lambda b: b.title)
assert summary(bs) == ORIG_LIST
assert "- The Left Hand of Darkness (Ursula K. Le Guin, 1969)" in summary(bs, width=30), summary(bs, width=30)
assert "- Kindr... (" in summary(bs, 5), summary(bs, 5)
d = tmp_copy(); c = os.path.join(d, "config.json"); cfg = json.load(open(c)); cfg["title_width"] = 5; json.dump(cfg, open(c, "w"))
assert "- A Wiz... (Ursula K. Le Guin, 1968)" in cli("list", cwd=d), cli("list", cwd=d)
cfg.pop("title_width"); json.dump(cfg, open(c, "w")); assert cli("list", cwd=d).strip() == ORIG_LIST
assert cli("list").strip() == ORIG_LIST
''',
 "Y-4": '''
from shelf import store
from shelf.report import tag_counts
assert [tuple(x) for x in tag_counts(data())] == [("fantasy", 1), ("history", 2), ("mystery", 1), ("sf", 2)], tag_counts(data())
p = tmp_file("b.json"); json.dump([{"title": "T", "author": "A", "year": 2000}], open(p, "w"))
assert store.load(p)[0].tags == [], store.load(p)
assert cli("tags").strip() == "fantasy\\t1\\nhistory\\t2\\nmystery\\t1\\nsf\\t2", cli("tags")
assert cli("list").strip() == ORIG_LIST
''',
}

def check(task_id, ws):
    task = TASKS[task_id]; fx = FX[task["fx"]]
    tmp = tempfile.mkdtemp(); w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna", ".pi"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    res = {"task": task_id, "ws": ws}
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["tests_ok"] = t.returncode == 0
    if not res["tests_ok"]: res["tests_err"] = t.stderr[-400:]
    res["changed"] = check_xr.changed_files(fx, ws); fxw = check_xr.check_dy.walk(fx)
    res["extra_new"] = [c for c in res["changed"] if c not in task["allowed"] and c not in fxw]
    res["outside_allowed"] = [c for c in res["changed"] if c not in task["allowed"] and c in fxw]
    p = subprocess.run([sys.executable, "-B", "-c", PRE + PROBES[task_id]], cwd=w, env=env, capture_output=True, text=True, timeout=120)
    res["probe_ok"] = p.returncode == 0
    if not res["probe_ok"]: res["probe_err"] = p.stderr.strip().splitlines()[-1][:300] if p.stderr.strip() else "exit %d" % p.returncode
    res["pass"] = bool(res["tests_ok"] and not res["outside_allowed"] and res["probe_ok"])
    shutil.rmtree(tmp, ignore_errors=True)
    return res

if __name__ == "__main__":
    r = check(sys.argv[1], os.path.abspath(sys.argv[2])); print(json.dumps(r, ensure_ascii=False)); sys.exit(0 if r["pass"] else 1)
