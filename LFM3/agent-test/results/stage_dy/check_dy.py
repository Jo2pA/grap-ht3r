"""段階DY の合否判定（2026-11-29、回す前に固定）。

使い方: python3 -I check_dy.py <task_id> <作業フォルダ>  → JSON を表示、合格なら終了コード 0
合格の条件（全部）:
  1. 既存のテスト（python3 -m unittest discover -s tests）が通る
  2. 変わったファイルが tasks.json の allowed の中だけ（作業ログ・.luna・__pycache__ 等は数えない）
  3. 課題ごとの確かめ（PROBES）が通る
作業フォルダの中身はここでは書き換えない（写しの上で動かす）。
"""
import json, os, shutil, subprocess, sys, tempfile, textwrap, filecmp

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixture")
IGNORE_DIRS = {"__pycache__", ".luna", ".pi", ".git", "docs"}
IGNORE_FILES = {"LUNA_WORKLOG.md", ".DS_Store"}

ORIG_SUMMARY = ('4 books, average year 1974\n- The Left Hand of Dar... (Ursula K. Le Guin, 1969)\n'
                '- A Wizard of Earthsea (Ursula K. Le Guin, 1968)\n- Kindred (Octavia E. Butler, 1979)\n'
                '- The Name of the Rose (Umberto Eco, 1980)')

PRE = textwrap.dedent('''
import json, os, subprocess, sys, shutil, tempfile, inspect, dataclasses, glob
WS = os.getcwd()
def books():
    from shelf import store
    return store.load(os.path.join(WS, "books.json"))
def cli(*args, cwd=None):
    r = subprocess.run([sys.executable, "-B", "-m", "shelf.cli", *args], cwd=cwd or WS,
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, ("cli exit", r.returncode, r.stderr[-300:])
    return r.stdout
def tmp_copy():
    d = tempfile.mkdtemp()
    dst = os.path.join(d, "ws")
    shutil.copytree(WS, dst, ignore=shutil.ignore_patterns("__pycache__", ".luna"))
    return dst
''')

PROBES = {
 "T1-1": '''
c = json.load(open("config.json"))
assert c == {"page_size": 25, "default_sort": "title"}, c
''',
 "T1-2": '''
orig = open(os.environ["DY_FIXTURE"] + "/README.md").read().rstrip("\\n").split("\\n")
now = open("README.md").read().rstrip("\\n").split("\\n")
assert now[:len(orig)] == orig, "earlier lines changed"
rest = [l for l in now[len(orig):] if l.strip()]
assert rest == ["## License", "MIT"], rest
''',
 "T1-3": '''
from shelf.textutil import truncate
assert inspect.signature(truncate).parameters["length"].default == 30
assert truncate("a" * 31) == "a" * 30 + "..."
assert truncate("a" * 30) == "a" * 30
''',
 "T1-4": '''
from shelf.models import Book
names = [f.name for f in dataclasses.fields(Book)]
assert names == ["title", "author", "year", "tags", "isbn"], names
b = Book("t", "a", 1)
assert b.isbn == "" and b.tags == []
''',
 "T1-5": '''
r = subprocess.run([sys.executable, "-B", "-m", "shelf.cli", "-h"], capture_output=True, text=True)
assert "List all books" in r.stdout and "Show books" not in r.stdout, r.stdout
''',
 "T2-1": '''
from shelf import store
bs = books()
assert len(store.find_by_author(bs, "ursula k. le guin")) == 2
assert len(store.find_by_author(bs, "Ursula K. Le Guin")) == 2
assert len(store.find_by_author(bs, "UMBERTO ECO")) == 1
assert store.find_by_author(bs, "Nobody") == []
''',
 "T2-2": '''
from shelf.report import summary
assert summary([]) == "No books."
assert summary(books()) == os.environ["DY_ORIG_SUMMARY"], summary(books())
''',
 "T2-3": '''
from shelf.textutil import slugify
assert slugify("Hello World!") == "hello-world"
assert slugify("  Kindred") == "kindred"
assert slugify("A--B") == "a-b"
assert slugify("!x!") == "x"
assert slugify("The Name of the Rose") == "the-name-of-the-rose"
''',
 "T2-4": '''
from shelf import store
p = os.path.join(tempfile.mkdtemp(), "b.json")
json.dump([{"title": "X", "author": "Y", "year": 2000},
           {"title": "Z", "author": "W", "year": 2001, "tags": ["q"]}], open(p, "w"))
bs = store.load(p)
assert bs[0].tags == [] and bs[1].tags == ["q"]
assert len(books()) == 4
''',
 "T2-5": '''
d = tmp_copy()
cli("add", "Title", "Author", "2001", cwd=d)
rows = json.load(open(os.path.join(d, "books.json")))
assert rows[-1]["year"] == 2001 and type(rows[-1]["year"]) is int, rows[-1]
assert len(rows) == 5
''',
 "T3-1": '''
from shelf import store
t = sorted(b.title for b in store.find_by_tag(books(), "history"))
assert t == ["Kindred", "The Name of the Rose"], t
assert store.find_by_tag(books(), "none") == []
out = cli("list", "--tag", "sf")
assert "Left Hand" in out and "Kindred" in out, out
assert "Wizard" not in out and "Name of the Rose" not in out, out
out = cli("list")
assert all(k in out for k in ["Left Hand", "Wizard", "Kindred", "Name of the Rose"]), out
''',
 "T3-2": '''
from shelf import textutil
assert hasattr(textutil, "shorten") and not hasattr(textutil, "truncate")
assert textutil.shorten("a" * 25) == "a" * 20 + "..."
from shelf.report import summary
assert summary(books()) == os.environ["DY_ORIG_SUMMARY"]
for f in glob.glob("shelf/*.py"):
    assert "truncate" not in open(f).read(), f
''',
 "T3-3": '''
c = json.load(open("config.json"))
assert c == {"page_size": 10, "default_sort": "year"}, c
def order(out):
    keys = ["Wizard", "Left Hand", "Kindred", "Name of the Rose"]
    return sorted(keys, key=lambda k: out.index(k))
assert order(cli("list")) == ["Wizard", "Left Hand", "Kindred", "Name of the Rose"]
d = tmp_copy()
json.dump({"page_size": 10, "default_sort": "title"}, open(os.path.join(d, "config.json"), "w"))
assert order(cli("list", cwd=d)) == ["Wizard", "Kindred", "Left Hand", "Name of the Rose"]
''',
 "T3-4": '''
from shelf import slug, textutil, store
assert slug.slugify("Hello World") == "hello-world"
assert not hasattr(textutil, "slugify"), "slugify still in textutil"
assert store.slugify is slug.slugify
assert store.book_id(books()[2]) == "kindred"
for f in glob.glob("shelf/*.py") + glob.glob("tests/*.py"):
    s = open(f).read()
    assert "textutil import slugify" not in s, f
''',
 "T3-5": '''
from shelf.report import count_by_author
c = count_by_author(books())
assert c == {"Ursula K. Le Guin": 2, "Octavia E. Butler": 1, "Umberto Eco": 1}, c
lines = [l for l in cli("stats").splitlines() if l.strip()]
assert lines == ["Octavia E. Butler: 1", "Umberto Eco: 1", "Ursula K. Le Guin: 2"], lines
''',
}


def walk(root):
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in IGNORE_DIRS]
        for f in files:
            if f in IGNORE_FILES or f.endswith(".pyc"):
                continue
            p = os.path.join(d, f)
            out[os.path.relpath(p, root)] = p
    return out


def changed_files(ws):
    a, b = walk(FIXTURE), walk(ws)
    ch = []
    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b or not filecmp.cmp(a[k], b[k], shallow=False):
            ch.append(k)
    return ch


def check(task_id, ws):
    task = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks.json")))["tasks"]}[task_id]
    tmp = tempfile.mkdtemp()
    w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1",
           "DY_FIXTURE": FIXTURE, "DY_ORIG_SUMMARY": ORIG_SUMMARY}
    res = {"task": task_id, "ws": ws}
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                       cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["tests_ok"] = t.returncode == 0
    if not res["tests_ok"]:
        res["tests_err"] = t.stderr[-400:]
    ch = changed_files(ws)
    res["changed"] = ch
    res["outside_allowed"] = [c for c in ch if c not in task["allowed"]]
    p = subprocess.run([sys.executable, "-B", "-c", PRE + PROBES[task_id]], cwd=w, env=env,
                       capture_output=True, text=True, timeout=60)
    res["probe_ok"] = p.returncode == 0
    if not res["probe_ok"]:
        res["probe_err"] = p.stderr.strip().splitlines()[-1][:300] if p.stderr.strip() else "exit %d" % p.returncode
    res["pass"] = res["tests_ok"] and not res["outside_allowed"] and res["probe_ok"]
    shutil.rmtree(tmp, ignore_errors=True)
    return res


if __name__ == "__main__":
    r = check(sys.argv[1], os.path.abspath(sys.argv[2]))
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r["pass"] else 1)
