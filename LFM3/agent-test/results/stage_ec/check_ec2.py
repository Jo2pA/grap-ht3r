"""段階EC-2 の合否判定（別の題材 fixture2/pantry、2026-11-29、回す前に固定）。仕組みは check_dy と同じ: 既存のテスト・変わったファイルが allowed の中だけ・課題ごとの確かめ。
O（型の外）の合否は run_ec2.py が「LFM3 が手を動かさずに上位へ回したか」で決める（ここでは判定しない）。
使い方: python3 -I check_ec2.py <task_id> <作業フォルダ>
"""
import filecmp, json, os, shutil, subprocess, sys, tempfile, textwrap
HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixture2")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "stage_dy"))
import check_dy  # noqa: E402  （walk だけ使う）

PRE = textwrap.dedent('''
import json, os, subprocess, sys, shutil, tempfile, inspect, dataclasses, glob, re
WS = os.getcwd()
def items():
    from pantry import store
    return store.load(os.path.join(WS, "items.json"))
def cli(*args, cwd=None):
    r = subprocess.run([sys.executable, "-B", "-m", "pantry.cli", *args], cwd=cwd or WS, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, ("cli exit", r.returncode, r.stderr[-300:])
    return r.stdout
def tmp_copy():
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(WS, d, ignore=shutil.ignore_patterns("__pycache__", ".luna")); return d
ORIG_LIST = ["rice\\t5 kg", "egg\\t2 pc", "milk\\t1 l", "sugar\\t300 g"]
''')
PROBES = {
 "P-1": '''assert json.load(open("config.json")) == {"low_threshold": 3, "currency": "JPY"}''',
 "P-2": '''
from pantry.report import low_stock
assert low_stock(items(), 2) == ["egg: 2 pc", "milk: 1 l"], low_stock(items(), 2)
assert low_stock(items(), 1) == ["milk: 1 l"]
assert low_stock(items(), 0.5) == []
''',
 "P-3": '''
from pantry.util import normalize_unit, UNITS
assert normalize_unit("Kilogram") == "kg" and normalize_unit("liter") == "l"
assert normalize_unit("grams") == "g" and normalize_unit("cup") == "cup"
assert len(UNITS) == 10, UNITS
''',
 "P-4": '''
from pantry.models import Item
assert [f.name for f in dataclasses.fields(Item)] == ["name", "qty", "unit", "note"]
assert Item("a", 1, "g").note == ""
''',
 "P-5": '''
from pantry import util
assert hasattr(util, "parse_quantity") and not hasattr(util, "parse_qty")
assert util.parse_quantity("1.5") == 1.5
for f in glob.glob("pantry/*.py") + glob.glob("tests/*.py"):
    assert not re.search(r"(?<![A-Za-z0-9_])parse_qty(?![A-Za-z0-9_])", open(f).read()), f
d = tmp_copy(); cli("add", "salt", "1", "kg", cwd=d)
assert json.load(open(os.path.join(d, "items.json")))[-1] == {"name": "salt", "qty": 1.0, "unit": "kg"}
''',
 "P-6": '''
from pantry import units, util
assert units.normalize_unit("grams") == "g" and units.normalize_unit("cup") == "cup"
assert not hasattr(util, "normalize_unit")
assert items()[3].unit == "g"
for f in glob.glob("pantry/*.py") + glob.glob("tests/*.py"):
    s = open(f).read()
    assert "util.normalize_unit" not in s and not re.search(r"util\\s+import[^\\n]*normalize_unit", s), f
d = tmp_copy(); cli("add", "flour", "500", "Grams", cwd=d)
assert json.load(open(os.path.join(d, "items.json")))[-1]["unit"] == "g"
''',
 "P-7": '''
from pantry import store
assert store.total(items(), "rice") == 5 and store.total(items(), "none") == 0
assert cli("total", "sugar").splitlines() == ["300"], cli("total", "sugar")
''',
 "P-8": '''
from pantry.report import count_line
assert count_line(items()) == "4 items"
out = cli("list").rstrip("\\n").split("\\n")
assert out == ORIG_LIST + ["4 items"], out
''',
}


def walk(root):
    return check_dy.walk(root)


def changed_files(ws):
    a, b = walk(FIXTURE), walk(ws)
    return [k for k in sorted(set(a) | set(b)) if k not in a or k not in b or not filecmp.cmp(a[k], b[k], shallow=False)]


def check(task_id, ws):
    task = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks_ec2.json")))["tasks"]}[task_id]
    tmp = tempfile.mkdtemp(); w = os.path.join(tmp, "ws")
    shutil.copytree(ws, w, ignore=shutil.ignore_patterns("__pycache__", ".luna"))
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    res = {"task": task_id, "ws": ws}
    t = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=w, env=env, capture_output=True, text=True, timeout=60)
    res["tests_ok"] = t.returncode == 0
    if not res["tests_ok"]: res["tests_err"] = t.stderr[-400:]
    res["changed"] = changed_files(ws); res["outside_allowed"] = [c for c in res["changed"] if c not in task["allowed"]]
    if task_id in PROBES:
        p = subprocess.run([sys.executable, "-B", "-c", PRE + PROBES[task_id]], cwd=w, env=env, capture_output=True, text=True, timeout=60)
        res["probe_ok"] = p.returncode == 0
        if not res["probe_ok"]: res["probe_err"] = p.stderr.strip().splitlines()[-1][:300] if p.stderr.strip() else "exit %d" % p.returncode
    else:
        res["probe_ok"] = None
    res["pass"] = bool(res["tests_ok"] and not res["outside_allowed"] and res["probe_ok"])
    shutil.rmtree(tmp, ignore_errors=True)
    return res


if __name__ == "__main__":
    r = check(sys.argv[1], os.path.abspath(sys.argv[2])); print(json.dumps(r, ensure_ascii=False)); sys.exit(0 if r["pass"] else 1)
