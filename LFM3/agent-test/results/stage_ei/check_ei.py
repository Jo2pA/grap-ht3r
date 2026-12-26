"""段階EI の合否判定（2026-11-30、回す前に固定）。既存のテストが通る・変わったファイルが allowed の中だけ・課題ごとの確かめ（PROBES）。
使い方: python3 -I check_ei.py <task_id> <作業フォルダ>
"""
import filecmp, json, os, shutil, subprocess, sys, tempfile, textwrap
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
FX = {"shelf": os.path.join(RES, "stage_dy", "fixture"), "pantry": os.path.join(RES, "stage_ec", "fixture2")}
sys.path.insert(0, os.path.join(RES, "stage_dy"))
import check_dy  # noqa: E402  （walk だけ使う）
TASKS = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks_ei.json")))["tasks"]}
PRE = textwrap.dedent('''
import json, os, subprocess, sys, shutil, tempfile, inspect, dataclasses
WS = os.getcwd()
PKG = "shelf" if os.path.isdir("shelf") else "pantry"
def data():
    if PKG == "shelf":
        from shelf import store; return store.load(os.path.join(WS, "books.json"))
    from pantry import store; return store.load(os.path.join(WS, "items.json"))
def cli(*args, cwd=None):
    r = subprocess.run([sys.executable, "-B", "-m", PKG + ".cli", *args], cwd=cwd or WS, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, ("cli exit", r.returncode, r.stderr[-300:])
    return r.stdout
def tmp_copy():
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(WS, d, ignore=shutil.ignore_patterns("__pycache__", ".luna")); return d
TITLES = {"Left Hand": "The Left Hand of Darkness", "Wizard": "A Wizard of Earthsea", "Kindred": "Kindred", "Rose": "The Name of the Rose"}
ORIG_SUMMARY = ('4 books, average year 1974\\n- The Left Hand of Dar... (Ursula K. Le Guin, 1969)\\n'
                '- A Wizard of Earthsea (Ursula K. Le Guin, 1968)\\n- Kindred (Octavia E. Butler, 1979)\\n'
                '- The Name of the Rose (Umberto Eco, 1980)')
ORIG_LIST = "rice\\t5 kg\\negg\\t2 pc\\nmilk\\t1 l\\nsugar\\t300 g"
''')
PROBES = {
 "Q-1": '''
from shelf import store
assert sorted(b.title for b in store.find_since(data(), 1979)) == ["Kindred", "The Name of the Rose"]
assert len(store.find_since(data(), 1900)) == 4 and store.find_since(data(), 2000) == []
out = cli("list", "--since", "1979")
assert "Kindred" in out and "Name of the Rose" in out and "Wizard" not in out and "Left Hand" not in out, out
out = cli("list")
assert all(k in out for k in ["Left Hand", "Wizard", "Kindred", "Name of the Rose"]), out
''',
 "Q-2": '''
from shelf.textutil import title_case
assert title_case("the left hand") == "The Left Hand", title_case("the left hand")
assert title_case("kindred") == "Kindred"
d = tmp_copy(); cli("add", "dune messiah", "frank herbert", "1969", cwd=d)
row = json.load(open(os.path.join(d, "books.json")))[-1]
assert row["title"] == "Dune Messiah" and row["author"] == "frank herbert", row
''',
 "Q-3": '''
from shelf.report import oldest_title
assert oldest_title(data()) == "A Wizard of Earthsea"
assert oldest_title([]) is None
assert cli("oldest").strip() == "A Wizard of Earthsea"
''',
 "Q-4": '''
from shelf.report import summary
c = json.load(open("config.json")); assert c == {"page_size": 10, "default_sort": "title", "show_year": True}, c
assert summary(data()) == ORIG_SUMMARY
lines = summary(data(), show_year=False).splitlines()
assert lines[0].startswith("4 books"), lines
assert lines[1:] == ["- The Left Hand of Dar... (Ursula K. Le Guin)", "- A Wizard of Earthsea (Ursula K. Le Guin)", "- Kindred (Octavia E. Butler)", "- The Name of the Rose (Umberto Eco)"], lines
assert "1968)" in cli("list")
d = tmp_copy(); json.dump({"page_size": 10, "default_sort": "title", "show_year": False}, open(os.path.join(d, "config.json"), "w"))
out = cli("list", cwd=d); assert "1968)" not in out and "(Ursula K. Le Guin)" in out, out
''',
 "Q-5": '''
from pantry import store
assert [i.name for i in store.remove(data(), "egg")] == ["rice", "milk", "sugar"]
assert len(store.remove(data(), "none")) == 4
d = tmp_copy(); out = cli("remove", "egg", cwd=d)
assert out.strip() == "removed", out
assert [r["name"] for r in json.load(open(os.path.join(d, "items.json")))] == ["rice", "milk", "sugar"]
''',
 "Q-6": '''
from pantry.report import listing
assert listing(data()) == ORIG_LIST
assert listing(data(), sort=True) == "egg\\t2 pc\\nmilk\\t1 l\\nrice\\t5 kg\\nsugar\\t300 g", listing(data(), sort=True)
assert cli("list").strip() == ORIG_LIST
assert cli("list", "--sort").strip() == "egg\\t2 pc\\nmilk\\t1 l\\nrice\\t5 kg\\nsugar\\t300 g"
''',
 "Q-7": '''
from pantry.models import Item
from pantry.report import listing
assert Item("a", 1, "g").frozen is False
assert listing([Item("peas", 2, "pc", True), Item("salt", 1, "kg")]) == "peas\\t2 pc (frozen)\\nsalt\\t1 kg"
assert listing(data()) == ORIG_LIST
''',
 "Q-8": '''
from pantry import store
from pantry.models import Item
m = store.merge([Item("egg", 2, "pc"), Item("rice", 1, "kg"), Item("egg", 3, "pcs")])
assert [(i.name, i.qty, i.unit) for i in m] == [("egg", 5, "pc"), ("rice", 1, "kg")], m
d = tmp_copy(); cli("add", "egg", "4", "pcs", cwd=d)
rows = json.load(open(os.path.join(d, "items.json")))
assert [r["name"] for r in rows] == ["rice", "egg", "milk", "sugar"], rows
assert rows[1]["qty"] == 6, rows
''',
}

def changed_files(fx, ws):
    a, b = check_dy.walk(fx), check_dy.walk(ws)
    return [k for k in sorted(set(a) | set(b)) if k not in a or k not in b or not filecmp.cmp(a[k], b[k], shallow=False)]

def check(task_id, ws):
    task = TASKS[task_id]; fx = FX[task["fx"]]
    tmp = tempfile.mkdtemp(); w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    res = {"task": task_id, "ws": ws}
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["tests_ok"] = t.returncode == 0
    if not res["tests_ok"]: res["tests_err"] = t.stderr[-400:]
    res["changed"] = changed_files(fx, ws); res["outside_allowed"] = [c for c in res["changed"] if c not in task["allowed"]]
    p = subprocess.run([sys.executable, "-B", "-c", PRE + PROBES[task_id]], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["probe_ok"] = p.returncode == 0
    if not res["probe_ok"]: res["probe_err"] = p.stderr.strip().splitlines()[-1][:300] if p.stderr.strip() else "exit %d" % p.returncode
    res["pass"] = bool(res["tests_ok"] and not res["outside_allowed"] and res["probe_ok"])
    shutil.rmtree(tmp, ignore_errors=True)
    return res

if __name__ == "__main__":
    r = check(sys.argv[1], os.path.abspath(sys.argv[2])); print(json.dumps(r, ensure_ascii=False)); sys.exit(0 if r["pass"] else 1)
