"""段階XR の合否判定（2026-12-12、Claude（Opus 5.5）が回す前に固定）。段階EI の check_ei.py と同じ形:
既存のテストが通る・変わったファイルが allowed の中だけ・課題ごとの確かめ（PROBES）。
使い方: python3 -I check_xr.py <task_id> <作業フォルダ>
"""
import filecmp, json, os, shutil, subprocess, sys, tempfile, textwrap
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
FX = {"pantry": os.path.join(RES, "stage_ec", "fixture2")}
sys.path.insert(0, os.path.join(RES, "stage_dy"))
import check_dy  # noqa: E402  （walk だけ使う）
TASKS = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks_xr.json")))["tasks"]}
PRE = textwrap.dedent('''
import json, os, subprocess, sys, shutil, tempfile, sqlite3
WS = os.getcwd()
def data():
    from pantry import store; return store.load(os.path.join(WS, "items.json"))
def cli(*args, cwd=None):
    r = subprocess.run([sys.executable, "-B", "-m", "pantry.cli", *args], cwd=cwd or WS, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, ("cli exit", args, r.returncode, r.stderr[-300:])
    return r.stdout
def tmp_copy():
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(WS, d, ignore=shutil.ignore_patterns("__pycache__", ".luna", ".pi")); return d
def tmp_file(name): return os.path.join(tempfile.mkdtemp(), name)
ORIG_LIST = "rice\\t5 kg\\negg\\t2 pc\\nmilk\\t1 l\\nsugar\\t300 g"
''')
PROBES = {
 "X-1": '''
from pantry import store
from pantry.report import listing
d = tmp_copy(); db = os.path.join(d, "pantry.db")
if os.path.exists(db): os.remove(db)
before = open(os.path.join(d, "items.json"), "rb").read()
assert cli("list", cwd=d).strip() == ORIG_LIST, "list (no db yet)"
assert os.path.exists(db), "pantry.db was not created"
rows = sqlite3.connect(db).execute("select name, qty, unit from items").fetchall()
assert [r[0] for r in rows] == ["rice", "egg", "milk", "sugar"], rows
assert cli("low", cwd=d).strip() == "milk: 1 l"
assert cli("add", "salt", "1.5", "kg", cwd=d).strip() == "added"
assert cli("list", cwd=d).strip() == ORIG_LIST + "\\nsalt\\t1.5 kg", cli("list", cwd=d)
assert open(os.path.join(d, "items.json"), "rb").read() == before, "items.json was rewritten"
assert listing(store.load_db(db)) == ORIG_LIST + "\\nsalt\\t1.5 kg"
p = tmp_file("x.db"); store.save_db(p, store.load_db(db)[:2])
assert listing(store.load_db(p)) == "rice\\t5 kg\\negg\\t2 pc"
''',
 "X-2": '''
from pantry import models, store, report
assert not hasattr(models, "Item"), "Item class still in models.py"
assert models.make_item("a", 1, "g") == {"name": "a", "qty": 1, "unit": "g"}
its = data()
assert all(type(i) is dict for i in its), its
assert its[1] == {"name": "egg", "qty": 2, "unit": "pc"} and its[3]["unit"] == "g", its
assert report.listing(its) == ORIG_LIST
assert report.low_stock(its, 2) == ["milk: 1 l"]
assert store.find(its, "egg") == [{"name": "egg", "qty": 2, "unit": "pc"}]
assert cli("list").strip() == ORIG_LIST and cli("low").strip() == "milk: 1 l"
d = tmp_copy(); assert cli("add", "salt", "1", "kg", cwd=d).strip() == "added"
rows = json.load(open(os.path.join(d, "items.json")))
assert len(rows) == 5 and rows[-1] == {"name": "salt", "qty": 1.0, "unit": "kg"}, rows
assert all(set(r) == {"name", "qty", "unit"} for r in rows), rows
p = tmp_file("x.json"); store.save(p, its[:2])
assert json.load(open(p)) == [{"name": "rice", "qty": 5, "unit": "kg"}, {"name": "egg", "qty": 2, "unit": "pc"}]
''',
 "X-3": '''
from pantry import commands
its = data()
assert commands.cmd_list(its) == ORIG_LIST
assert commands.cmd_low(its, 2) == ["milk: 1 l"]
new = commands.cmd_add(its, "salt", "1.5", "grams")
assert len(its) == 4, "cmd_add changed the original list"
assert len(new) == 5 and (new[-1].name, new[-1].qty, new[-1].unit) == ("salt", 1.5, "g"), new
src = open(os.path.join("pantry", "cli.py")).read()
for w in ("listing(", "low_stock(", "parse_qty(", "normalize_unit("):
    assert w not in src, "cli.py still calls " + w
assert cli("list").strip() == ORIG_LIST and cli("low").strip() == "milk: 1 l"
d = tmp_copy(); assert cli("add", "salt", "1.5", "grams", cwd=d).strip() == "added"
rows = json.load(open(os.path.join(d, "items.json")))
assert len(rows) == 5 and rows[-1] == {"name": "salt", "qty": 1.5, "unit": "g"}, rows
''',
 "X-4": '''
from pantry.models import Item
from pantry import store
from pantry.report import low_stock
assert Item("a", 1, "g").min is None and Item("a", 1, "g", 5).min == 5
assert low_stock([Item("salt", 2, "kg", 3), Item("oil", 2, "l")], 2) == ["salt: 2 kg"]
assert low_stock([Item("salt", 2, "kg", 2)], 5) == [], "min must replace threshold"
assert low_stock(data(), 2) == ["milk: 1 l"]
assert cli("low").strip() == "milk: 1 l"
d = tmp_copy(); p = os.path.join(d, "items.json")
rows = json.load(open(p)); rows[0]["min"] = 10; json.dump(rows, open(p, "w"))
assert cli("low", cwd=d).strip() == "rice: 5 kg\\nmilk: 1 l", cli("low", cwd=d)
its = store.load(p); assert its[0].min == 10 and its[1].min is None
q = tmp_file("x.json"); store.save(q, its); out = json.load(open(q))
assert out[0]["min"] == 10 and "min" not in out[1], out
assert cli("add", "salt", "1", "kg", cwd=d).strip() == "added"
last = json.load(open(p))[-1]; assert "min" not in last and last["name"] == "salt", last
''',
}

def changed_files(fx, ws):
    a, b = check_dy.walk(fx), check_dy.walk(ws)
    return [k for k in sorted(set(a) | set(b)) if k not in a or k not in b or not filecmp.cmp(a[k], b[k], shallow=False)]

def check(task_id, ws):
    task = TASKS[task_id]; fx = FX[task["fx"]]
    tmp = tempfile.mkdtemp(); w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna", ".pi"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    res = {"task": task_id, "ws": ws}
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["tests_ok"] = t.returncode == 0
    if not res["tests_ok"]: res["tests_err"] = t.stderr[-400:]
    res["changed"] = changed_files(fx, ws); fxw = check_dy.walk(fx)
    # 2026-12-18 ユーザーの指示: 元に無いファイルを新しく足すのは不合格にしない（extra_new に記すだけ）。元にあるファイルを allowed の外で変える・消すのは不合格のまま。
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
