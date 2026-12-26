"""段階HX の合否判定（2026-12-19、Claude（Opus 5.5）が回す前に固定）。check_xr.py と同じ形（既存のテストが通る・
元にあるファイルを allowed の外で変えていない・課題ごとの確かめ PROBES）で、課題と確かめだけ HX のもの。
使い方: python3 -I check_hx.py <task_id> <作業フォルダ>
"""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_xr"))
import check_xr  # noqa: E402  （PRE・FX・changed_files・check_dy を借りる）
FX = check_xr.FX
TASKS = {t["id"]: t for t in json.load(open(os.path.join(HERE, "tasks_hx.json")))["tasks"]}
PROBES = {
 "H-1": '''
from pantry import store
its = data(); new = store.remove(its, "egg")
assert len(its) == 4, "remove changed the original list"
assert [i.name for i in new] == ["rice", "milk", "sugar"], new
assert [i.name for i in store.remove(its, "zzz")] == ["rice", "egg", "milk", "sugar"]
d = tmp_copy(); p = os.path.join(d, "items.json")
assert cli("add", "egg", "3", "pc", cwd=d).strip() == "added"
assert cli("remove", "egg", cwd=d).strip() == "removed 2", cli("remove", "egg", cwd=d)
assert [r["name"] for r in json.load(open(p))] == ["rice", "milk", "sugar"]
before = open(p, "rb").read()
r = subprocess.run([sys.executable, "-B", "-m", "pantry.cli", "remove", "zzz"], cwd=d, capture_output=True, text=True, timeout=30)
assert r.returncode == 1 and r.stdout.strip() == "not found", (r.returncode, r.stdout, r.stderr[-200:])
assert open(p, "rb").read() == before, "not found must not save"
assert cli("list").strip() == ORIG_LIST and cli("low").strip() == "milk: 1 l"
''',
 "H-2": '''
from pantry import config
p = tmp_file("c.json"); json.dump({"low_threshold": 5}, open(p, "w"))
assert config.load_config(p) == {"low_threshold": 5, "currency": "JPY"}, config.load_config(p)
assert config.load_config(tmp_file("none.json")) == {"low_threshold": 2, "currency": "JPY"}
q = tmp_file("c2.json"); json.dump({"currency": "USD", "x": 1}, open(q, "w"))
assert config.load_config(q) == {"low_threshold": 2, "currency": "USD", "x": 1}, config.load_config(q)
assert "def load_config" not in open(os.path.join("pantry", "cli.py")).read(), "cli.py still defines load_config"
d = tmp_copy(); json.dump({"low_threshold": 3}, open(os.path.join(d, "config.json"), "w"))
assert cli("low", cwd=d).strip() == "egg: 2 pc\\nmilk: 1 l", cli("low", cwd=d)
os.remove(os.path.join(d, "config.json")); assert cli("low", cwd=d).strip() == "milk: 1 l"
assert cli("list").strip() == ORIG_LIST
''',
 "H-3": '''
from pantry.util import to_base
from pantry.report import totals
from pantry.models import Item
assert tuple(to_base(1.5, "kg")) == (1500, "g") and tuple(to_base(2, "l")) == (2000, "ml"), (to_base(1.5, "kg"), to_base(2, "l"))
assert tuple(to_base(3, "pc")) == (3, "pc") and tuple(to_base(4, "box")) == (4, "box") and tuple(to_base(7, "g")) == (7, "g")
assert totals(data()) == ["g\\t5300", "ml\\t1000", "pc\\t2"], totals(data())
assert totals([Item("a", 0.5, "kg"), Item("b", 250, "g"), Item("c", 1, "box")]) == ["box\\t1", "g\\t750"]
assert cli("total").strip() == "g\\t5300\\nml\\t1000\\npc\\t2", cli("total")
assert cli("list").strip() == ORIG_LIST and cli("low").strip() == "milk: 1 l"
''',
 "H-4": '''
from pantry import store
p = tmp_file("x.json"); json.dump([{"name": "a", "qty": "1.5", "unit": "kg"}, {"name": "b", "qty": 2}], open(p, "w"))
its = store.load(p)
assert (its[0].qty, its[0].unit) == (1.5, "kg") and its[1].unit == "pc", its
q = tmp_file("y.json"); json.dump([{"name": "ok", "qty": 1, "unit": "g"}, {"name": "badone", "qty": -1, "unit": "g"}], open(q, "w"))
try:
    store.load(q)
except ValueError as e:
    assert "badone" in str(e), str(e)
else:
    raise AssertionError("no ValueError for negative qty")
n = open(os.path.join("tests", "test_pantry.py")).read().count("def test_")
assert n >= 6, ("tests added", n)
assert cli("list").strip() == ORIG_LIST and cli("low").strip() == "milk: 1 l"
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
    p = subprocess.run([sys.executable, "-B", "-c", check_xr.PRE + PROBES[task_id]], cwd=w, env=env, capture_output=True, text=True, timeout=120)
    res["probe_ok"] = p.returncode == 0
    if not res["probe_ok"]: res["probe_err"] = p.stderr.strip().splitlines()[-1][:300] if p.stderr.strip() else "exit %d" % p.returncode
    res["pass"] = bool(res["tests_ok"] and not res["outside_allowed"] and res["probe_ok"])
    shutil.rmtree(tmp, ignore_errors=True)
    return res

if __name__ == "__main__":
    r = check(sys.argv[1], os.path.abspath(sys.argv[2])); print(json.dumps(r, ensure_ascii=False)); sys.exit(0 if r["pass"] else 1)
