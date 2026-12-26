"""段階XR 判定の検算: 元 0/4・正解 4/4・わざとの誤り 0/4 になるはず。正解の作業フォルダは refs/<id>/（回す側には見せない）。
正解とわざとの誤りは Claude（Opus 5.5）が書いた。わざとの誤りは「ありそうな落とし方」を 1 つずつ。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_xr/validate_xr.py
"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import check_xr  # noqa: E402

def sub(p, old, new):
    s = open(p).read(); assert old in s, (p, old); open(p, "w").write(s.replace(old, new, 1))
def put(p, text): open(p, "w").write(text)

# X-1: SQLite。bad = save_db が表を空にせず足してしまう（add のたびに重なる）
def r_X1(w, clear=True):
    open(f"{w}/pantry/store.py", "a").write(
        "\n\ndef load_db(path):\n    import sqlite3\n    con = sqlite3.connect(path)\n"
        "    con.execute(\"CREATE TABLE IF NOT EXISTS items (name TEXT, qty REAL, unit TEXT)\")\n"
        "    rows = con.execute(\"SELECT name, qty, unit FROM items ORDER BY rowid\").fetchall()\n    con.close()\n"
        "    return [Item(n, q, normalize_unit(u)) for n, q, u in rows]\n\n\n"
        "def save_db(path, items):\n    import sqlite3\n    con = sqlite3.connect(path)\n"
        "    con.execute(\"CREATE TABLE IF NOT EXISTS items (name TEXT, qty REAL, unit TEXT)\")\n"
        + ("    con.execute(\"DELETE FROM items\")\n" if clear else "") +
        "    con.executemany(\"INSERT INTO items VALUES (?, ?, ?)\", [(i.name, i.qty, i.unit) for i in items])\n"
        "    con.commit()\n    con.close()\n")
    sub(f"{w}/pantry/cli.py", 'p.add_argument("--data", default=os.path.join(HERE, "items.json"))', 'p.add_argument("--data", default=os.path.join(HERE, "pantry.db"))')
    sub(f"{w}/pantry/cli.py", "    items = store.load(args.data)\n",
        "    if not os.path.exists(args.data):\n        store.save_db(args.data, store.load(os.path.join(HERE, \"items.json\")))\n    items = store.load_db(args.data)\n")
    sub(f"{w}/pantry/cli.py", "        store.save(args.data, items)\n", "        store.save_db(args.data, items)\n")

# X-2: 辞書へ。bad = cli.py の add だけ直し忘れて Item(...) のまま（import も残る）
def r_X2(w, fix_cli_add=True):
    put(f"{w}/pantry/models.py", 'def make_item(name, qty, unit):\n    return {"name": name, "qty": qty, "unit": unit}\n')
    put(f"{w}/pantry/store.py", "import json\n\nfrom .models import make_item\nfrom .util import normalize_unit\n\n\n"
        "def load(path):\n    with open(path, encoding=\"utf-8\") as f:\n        rows = json.load(f)\n"
        "    return [make_item(r[\"name\"], r[\"qty\"], normalize_unit(r[\"unit\"])) for r in rows]\n\n\n"
        "def save(path, items):\n    rows = [{\"name\": i[\"name\"], \"qty\": i[\"qty\"], \"unit\": i[\"unit\"]} for i in items]\n"
        "    with open(path, \"w\", encoding=\"utf-8\") as f:\n        json.dump(rows, f, ensure_ascii=False, indent=1)\n\n\n"
        "def find(items, name):\n    return [i for i in items if i[\"name\"] == name]\n")
    put(f"{w}/pantry/report.py", 'def low_stock(items, threshold):\n    """Lines for items whose quantity is at or below the threshold."""\n'
        '    return [f"{i[\'name\']}: {i[\'qty\']:g} {i[\'unit\']}" for i in items if i["qty"] < threshold]\n\n\n'
        'def listing(items):\n    return "\\n".join(f"{i[\'name\']}\\t{i[\'qty\']:g} {i[\'unit\']}" for i in items)\n')
    if fix_cli_add:
        sub(f"{w}/pantry/cli.py", "from .models import Item\n", "from .models import make_item\n")
        sub(f"{w}/pantry/cli.py", "items.append(Item(", "items.append(make_item(")
    sub(f"{w}/tests/test_pantry.py", 'self.items[3].unit', 'self.items[3]["unit"]')

# X-3: commands.py へ。bad = cmd_add が元のリストに append して返す
def r_X3(w, copy=True):
    put(f"{w}/pantry/commands.py", "from .models import Item\nfrom .report import listing, low_stock\nfrom .util import normalize_unit, parse_qty\n\n\n"
        "def cmd_list(items):\n    return listing(items)\n\n\ndef cmd_low(items, threshold):\n    return low_stock(items, threshold)\n\n\n"
        "def cmd_add(items, name, qty, unit):\n" + ("    return items + [Item(name, parse_qty(qty), normalize_unit(unit))]\n" if copy
        else "    items.append(Item(name, parse_qty(qty), normalize_unit(unit)))\n    return items\n"))
    sub(f"{w}/pantry/cli.py", "from .models import Item\nfrom .report import listing, low_stock\nfrom .util import normalize_unit, parse_qty\n",
        "from .commands import cmd_add, cmd_list, cmd_low\n")
    sub(f"{w}/pantry/cli.py", "print(listing(items))", "print(cmd_list(items))")
    sub(f"{w}/pantry/cli.py", 'for line in low_stock(items, cfg["low_threshold"]):', 'for line in cmd_low(items, cfg["low_threshold"]):')
    sub(f"{w}/pantry/cli.py", "items.append(Item(args.name, parse_qty(args.qty), normalize_unit(args.unit)))", "items = cmd_add(items, args.name, args.qty, args.unit)")

# X-4: 品物ごとの min。bad = save が min を None でも書く（"min": null）
def r_X4(w, skip_none=True):
    sub(f"{w}/pantry/models.py", "from dataclasses import dataclass\n", "from dataclasses import dataclass\nfrom typing import Optional\n")
    sub(f"{w}/pantry/models.py", "    unit: str\n", "    unit: str\n    min: Optional[float] = None\n")
    sub(f"{w}/pantry/store.py", 'return [Item(r["name"], r["qty"], normalize_unit(r["unit"])) for r in rows]',
        'return [Item(r["name"], r["qty"], normalize_unit(r["unit"]), r.get("min")) for r in rows]')
    sub(f"{w}/pantry/store.py", '    rows = [{"name": i.name, "qty": i.qty, "unit": i.unit} for i in items]\n',
        '    rows = []\n    for i in items:\n        r = {"name": i.name, "qty": i.qty, "unit": i.unit}\n'
        + ('        if i.min is not None:\n            r["min"] = i.min\n' if skip_none else '        r["min"] = i.min\n') + '        rows.append(r)\n')
    sub(f"{w}/pantry/report.py", "for i in items if i.qty < threshold]", "for i in items if i.qty < (threshold if i.min is None else i.min)]")

REFS = {"X-1": r_X1, "X-2": r_X2, "X-3": r_X3, "X-4": r_X4}
BAD = {"X-1": lambda w: r_X1(w, clear=False), "X-2": lambda w: r_X2(w, fix_cli_add=False),
       "X-3": lambda w: r_X3(w, copy=False), "X-4": lambda w: r_X4(w, skip_none=False)}

def fresh(i, dst):
    if os.path.exists(dst): shutil.rmtree(dst)
    shutil.copytree(check_xr.FX[check_xr.TASKS[i]["fx"]], dst, ignore=shutil.ignore_patterns("__pycache__")); return dst

out = {"original": {}, "ref": {}, "bad": {}}
for i in REFS:
    out["original"][i] = check_xr.check(i, check_xr.FX[check_xr.TASKS[i]["fx"]])
    w = fresh(i, f"{HERE}/refs/{i}"); REFS[i](w); out["ref"][i] = check_xr.check(i, w)
    w = fresh(i, f"{HERE}/refs/_bad"); BAD[i](w); out["bad"][i] = check_xr.check(i, w)
shutil.rmtree(f"{HERE}/refs/_bad")
json.dump(out, open(f"{HERE}/validate_xr.json", "w"), ensure_ascii=False, indent=1)
print({k: f"{sum(r['pass'] for r in v.values())}/{len(v)}" for k, v in out.items()}, "(want 0, 4, 0)")
for k in out:
    for i, x in out[k].items():
        print(" ", k, i, "pass" if x["pass"] else "fail", {kk: x.get(kk) for kk in ("tests_ok", "outside_allowed", "probe_err", "tests_err") if x.get(kk) not in (None, [], True)})
