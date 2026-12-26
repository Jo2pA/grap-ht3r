"""段階EB の新しい課題 H-1〜H-5 の合否判定（2026-11-29、回す前に固定）。仕組みは段階DY の check_dy.py と同じ（それを読み込んで使う）。
合格 = 既存のテストが通る・変わったファイルが allowed の中だけ・課題ごとの確かめ（PROBES）が通る。
使い方: python3 -I check_eb.py <task_id> <作業フォルダ>
"""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "stage_dy"))
import check_dy  # noqa: E402

PROBES = {
 "H-1": '''
from shelf.report import summary
from shelf.models import Book
orig = os.environ["DY_ORIG_SUMMARY"].split("\\n")
now = summary(books()).split("\\n")
assert now[0] == "4 books (average year 1974)", now[0]
assert now[1:] == orig[1:], now
assert summary([Book("X", "Y", 2000)]).split("\\n")[0] == "1 books (average year 2000)"
''',
 "H-2": '''
from shelf import store
t = sorted(b.title for b in store.find_by_title(books(), "the"))
assert t == ["The Left Hand of Darkness", "The Name of the Rose"], t
assert [b.title for b in store.find_by_title(books(), "WIZARD")] == ["A Wizard of Earthsea"]
assert store.find_by_title(books(), "zzz") == []
''',
 "H-3": '''
import re
from shelf import report
assert hasattr(report, "render_summary") and not hasattr(report, "summary")
assert report.render_summary(books()) == os.environ["DY_ORIG_SUMMARY"]
assert "4 books" in cli("list")
for f in glob.glob("shelf/*.py") + glob.glob("tests/*.py"):
    assert not re.search(r"(?<![A-Za-z0-9_])summary(?![A-Za-z0-9_])", open(f).read()), f
''',
 "H-4": '''
from shelf import search, store
assert not hasattr(store, "find_by_author"), "still in store"
assert len(search.find_by_author(books(), "Ursula K. Le Guin")) == 2
assert len(books()) == 4
for f in glob.glob("shelf/*.py") + glob.glob("tests/*.py"):
    s = open(f).read()
    assert "store.find_by_author" not in s and "store import find_by_author" not in s, f
''',
 "H-5": '''
assert cli("count").splitlines() == ["4"], cli("count")
assert "4 books" in cli("list")
orig = open(os.environ["DY_FIXTURE"] + "/README.md").read().rstrip("\\n").split("\\n")
now = open("README.md").read().rstrip("\\n").split("\\n")
i = orig.index("    python3 -m shelf.cli add \\"Title\\" \\"Author\\" 2001") + 1
assert now == orig[:i] + ["    python3 -m shelf.cli count"] + orig[i:], now
''',
}


def check(task_id, ws):
    task = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks_heldout.json")))["tasks"]}[task_id]
    tmp = tempfile.mkdtemp(); w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1",
           "DY_FIXTURE": check_dy.FIXTURE, "DY_ORIG_SUMMARY": check_dy.ORIG_SUMMARY}
    res = {"task": task_id, "ws": ws}
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["tests_ok"] = t.returncode == 0
    if not res["tests_ok"]:
        res["tests_err"] = t.stderr[-400:]
    ch = check_dy.changed_files(ws); res["changed"] = ch
    res["outside_allowed"] = [c for c in ch if c not in task["allowed"]]
    p = subprocess.run([sys.executable, "-B", "-c", check_dy.PRE + PROBES[task_id]], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["probe_ok"] = p.returncode == 0
    if not res["probe_ok"]:
        res["probe_err"] = p.stderr.strip().splitlines()[-1][:300] if p.stderr.strip() else "exit %d" % p.returncode
    res["pass"] = res["tests_ok"] and not res["outside_allowed"] and res["probe_ok"]
    shutil.rmtree(tmp, ignore_errors=True)
    return res


def check_any(task_id, ws):
    return check(task_id, ws) if task_id.startswith("H-") else check_dy.check(task_id, ws)


if __name__ == "__main__":
    r = check_any(sys.argv[1], os.path.abspath(sys.argv[2]))
    print(json.dumps(r, ensure_ascii=False)); sys.exit(0 if r["pass"] else 1)
