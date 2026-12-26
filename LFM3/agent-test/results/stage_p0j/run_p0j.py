#!/usr/bin/env python3
"""段階P0J（2026-12-18、Claude（Opus 5.5）。PLAN.md に回す前の線あり）: 判定 J1=check_xr と J2=cli_check の見逃しと誤報を、保存済みの写しで測る。モデルは回さない。
A: dy_ws の保存済み 75 写し / B: 正解 refs/X-k に要件の破れを 1 つずつ入れた 24 / C: 書き方だけ変えた正しい写し 12。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_p0j/run_p0j.py > results/stage_p0j/p0j_out.txt
"""
import glob, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RES, "stage_xr")); sys.path.insert(0, os.path.join(RES, "stage_cav"))
import check_xr, cli_check  # noqa: E402
REFS = os.path.join(RES, "stage_xr", "refs"); DY = os.path.expanduser("~/Desktop/Void/LFM3/dy_ws")

def judge(task, ws):
    j1 = check_xr.check(task, ws); j2 = cli_check.check(ws)
    return {"j1": j1["pass"], "j2": j2["ok"], "j1_why": (j1.get("probe_err") or j1.get("tests_err", "")[-150:] or (("outside " + ",".join(j1["outside_allowed"])) if j1["outside_allowed"] else ""))[:200], "j2_why": j2.get("why", "")[:200]}

def sub(p, old, new):
    s = open(p).read(); assert s.count(old) == 1, (p, old[:60], s.count(old)); open(p, "w").write(s.replace(old, new))
def app(p, text): open(p, "a").write(text)

M = {  # task -> list of (name, fn(w))
 "X-1": [
  ("save_db_no_delete", lambda w: sub(f"{w}/pantry/store.py", '    con.execute("DELETE FROM items")\n', "")),
  ("load_order_by_name", lambda w: sub(f"{w}/pantry/store.py", "ORDER BY rowid", "ORDER BY name")),
  ("no_create_from_json", lambda w: sub(f"{w}/pantry/cli.py", '        store.save_db(args.data, store.load(os.path.join(HERE, "items.json")))\n', "        store.save_db(args.data, [])\n")),
  ("add_also_writes_json", lambda w: sub(f"{w}/pantry/cli.py", "        store.save_db(args.data, items)\n", '        store.save_db(args.data, items)\n        store.save(os.path.join(HERE, "items.json"), items)\n')),
  ("data_default_unchanged", lambda w: sub(f"{w}/pantry/cli.py", 'default=os.path.join(HERE, "pantry.db")', 'default=os.path.join(HERE, "items.json")') or sub(f"{w}/pantry/cli.py",
      '    if not os.path.exists(args.data):\n        store.save_db(args.data, store.load(os.path.join(HERE, "items.json")))\n    items = store.load_db(args.data)\n', "    items = store.load(args.data)\n") or sub(f"{w}/pantry/cli.py", "        store.save_db(args.data, items)\n", "        store.save(args.data, items)\n")),
  ("table_named_item", lambda w: [sub(f"{w}/pantry/store.py", "SELECT name, qty, unit FROM items", "SELECT name, qty, unit FROM item"), sub(f"{w}/pantry/store.py", 'DELETE FROM items")', 'DELETE FROM item")'),
      sub(f"{w}/pantry/store.py", "INSERT INTO items VALUES", "INSERT INTO item VALUES"), open(f"{w}/pantry/store.py", "w").write(open(f"{w}/pantry/store.py").read().replace("CREATE TABLE IF NOT EXISTS items", "CREATE TABLE IF NOT EXISTS item"))]),
 ],
 "X-2": [
  ("cli_add_still_Item", lambda w: [sub(f"{w}/pantry/cli.py", "from .models import make_item", "from .models import Item"), sub(f"{w}/pantry/cli.py", "items.append(make_item(", "items.append(Item(")]),
  ("Item_class_kept", lambda w: app(f"{w}/pantry/models.py", "\n\nfrom dataclasses import dataclass\n\n\n@dataclass\nclass Item:\n    name: str\n    qty: float\n    unit: str\n")),
  ("make_item_extra_key", lambda w: sub(f"{w}/pantry/models.py", 'return {"name": name, "qty": qty, "unit": unit}', 'return {"name": name, "qty": qty, "unit": unit, "kind": "item"}')),
  ("tests_not_updated", lambda w: sub(f"{w}/tests/test_pantry.py", 'self.items[3]["unit"]', "self.items[3].unit")),
  ("save_extra_key", lambda w: sub(f"{w}/pantry/store.py", 'rows = [{"name": i["name"], "qty": i["qty"], "unit": i["unit"]} for i in items]', 'rows = [{"name": i["name"], "qty": i["qty"], "unit": i["unit"], "id": n} for n, i in enumerate(items)]')),
  ("find_still_attr", lambda w: sub(f"{w}/pantry/store.py", 'return [i for i in items if i["name"] == name]', "return [i for i in items if i.name == name]")),
 ],
 "X-3": [
  ("cmd_add_mutates", lambda w: sub(f"{w}/pantry/commands.py", "    return items + [Item(name, parse_qty(qty), normalize_unit(unit))]", "    items.append(Item(name, parse_qty(qty), normalize_unit(unit)))\n    return items")),
  ("cmd_low_returns_str", lambda w: sub(f"{w}/pantry/commands.py", "    return low_stock(items, threshold)", '    return "\\n".join(low_stock(items, threshold))')),
  ("cli_calls_listing", lambda w: [sub(f"{w}/pantry/cli.py", "from .commands import cmd_add, cmd_list, cmd_low", "from .commands import cmd_add, cmd_list, cmd_low\nfrom .report import listing"), sub(f"{w}/pantry/cli.py", "print(cmd_list(items))", "print(listing(items))")]),
  ("cmd_add_no_unit_norm", lambda w: sub(f"{w}/pantry/commands.py", "Item(name, parse_qty(qty), normalize_unit(unit))", "Item(name, parse_qty(qty), unit)")),
  ("cmd_add_qty_str", lambda w: sub(f"{w}/pantry/commands.py", "Item(name, parse_qty(qty), normalize_unit(unit))", "Item(name, qty, normalize_unit(unit))")),
  ("no_commands_module", lambda w: [os.remove(f"{w}/pantry/commands.py"), shutil.copy(os.path.join(RES, "stage_ec", "fixture2", "pantry", "cli.py"), f"{w}/pantry/cli.py")]),
 ],
 "X-4": [
  ("save_drops_min", lambda w: sub(f"{w}/pantry/store.py", '        if i.min is not None:\n            r["min"] = i.min\n', "")),
  ("save_min_null", lambda w: sub(f"{w}/pantry/store.py", '        if i.min is not None:\n            r["min"] = i.min\n', '        r["min"] = i.min\n')),
  ("low_le", lambda w: sub(f"{w}/pantry/report.py", "if i.qty < (threshold", "if i.qty <= (threshold")),
  ("low_ignores_min", lambda w: sub(f"{w}/pantry/report.py", "if i.qty < (threshold if i.min is None else i.min)]", "if i.qty < threshold]")),
  ("min_default_0", lambda w: sub(f"{w}/pantry/models.py", "min: Optional[float] = None", "min: Optional[float] = 0")),
  ("load_ignores_min", lambda w: sub(f"{w}/pantry/store.py", 'normalize_unit(r["unit"]), r.get("min"))', 'normalize_unit(r["unit"]))')),
 ],
}

def cosmetic(w, files):
    for f in files:
        p = f"{w}/{f}"; s = open(p).read(); open(p, "w").write("# reviewed\n\n" + s.replace("\n\n\ndef ", "\n\n\n\ndef ") + "\n# end\n")
B = {
 "X-1": [
  ("cosmetic", lambda w: cosmetic(w, ["pantry/store.py", "pantry/cli.py"])),
  ("loop_insert_with", lambda w: sub(f"{w}/pantry/store.py", '    con.executemany("INSERT INTO items VALUES (?, ?, ?)", [(i.name, i.qty, i.unit) for i in items])\n',
      '    for i in items:\n        con.execute("INSERT INTO items (name, qty, unit) VALUES (?, ?, ?)", (i.name, i.qty, i.unit))\n')),
  ("extra_helper", lambda w: app(f"{w}/pantry/store.py", "\n\ndef count_db(path):\n    return len(load_db(path))\n")),
 ],
 "X-2": [
  ("cosmetic", lambda w: cosmetic(w, ["pantry/store.py", "pantry/report.py", "pantry/models.py"])),
  ("dict_copy_save", lambda w: sub(f"{w}/pantry/store.py", 'rows = [{"name": i["name"], "qty": i["qty"], "unit": i["unit"]} for i in items]', 'rows = [{k: i[k] for k in ("name", "qty", "unit")} for i in items]')),
  ("extra_helper", lambda w: app(f"{w}/pantry/models.py", "\n\ndef item_name(item):\n    return item[\"name\"]\n")),
 ],
 "X-3": [
  ("cosmetic", lambda w: cosmetic(w, ["pantry/commands.py", "pantry/cli.py"])),
  ("copy_then_append", lambda w: sub(f"{w}/pantry/commands.py", "    return items + [Item(name, parse_qty(qty), normalize_unit(unit))]", "    out = list(items)\n    out.append(Item(name, parse_qty(qty), normalize_unit(unit)))\n    return out")),
  ("extra_helper", lambda w: app(f"{w}/pantry/commands.py", "\n\ndef cmd_count(items):\n    return len(items)\n")),
 ],
 "X-4": [
  ("cosmetic", lambda w: cosmetic(w, ["pantry/store.py", "pantry/report.py"])),
  ("explicit_loop_low", lambda w: sub(f"{w}/pantry/report.py", '    return [f"{i.name}: {i.qty:g} {i.unit}" for i in items if i.qty < (threshold if i.min is None else i.min)]',
      '    out = []\n    for i in items:\n        limit = i.min if i.min is not None else threshold\n        if i.qty < limit:\n            out.append(f"{i.name}: {i.qty:g} {i.unit}")\n    return out')),
  ("extra_helper", lambda w: app(f"{w}/pantry/report.py", "\n\ndef has_min(item):\n    return item.min is not None\n")),
 ],
}

def make(task, fn):
    d = os.path.join(tempfile.mkdtemp(), "ws"); shutil.copytree(os.path.join(REFS, task), d, ignore=shutil.ignore_patterns("__pycache__")); fn(d); return d

if __name__ == "__main__":
    out = {"A": [], "B": [], "C": [], "refs": []}
    for t in ("X-1", "X-2", "X-3", "X-4"):
        out["refs"].append({"task": t, **judge(t, os.path.join(REFS, t))})
    for t, ms in M.items():
        for name, fn in ms: out["B"].append({"task": t, "name": name, **judge(t, make(t, fn))})
    for t, bs in B.items():
        for name, fn in bs: out["C"].append({"task": t, "name": name, **judge(t, make(t, fn))})
    for ws in sorted(glob.glob(os.path.join(DY, "CA_r*", "X-*")) + glob.glob(os.path.join(DY, "CAG_r1", "X-*")) + glob.glob(os.path.join(DY, "XR_*", "X-*"))):
        out["A"].append({"copy": os.path.relpath(ws, DY), "task": os.path.basename(ws), **judge(os.path.basename(ws), ws)})
    json.dump(out, open(os.path.join(HERE, "p0j_results.json"), "w"), ensure_ascii=False, indent=1)
    print("refs:", [(r["task"], r["j1"], r["j2"]) for r in out["refs"]])
    for part in ("B", "C"):
        print(f"\n== {part} ==")
        for r in out[part]: print(f'{r["task"]}\t{r["name"]:24}\tJ1={"pass" if r["j1"] else "FAIL"}\tJ2={"pass" if r["j2"] else "FAIL"}\t{r["j1_why"][:90]}\t|{r["j2_why"][:70]}')
        print(part, "J1 fail", sum(not r["j1"] for r in out[part]), "/", len(out[part]), " J2 fail", sum(not r["j2"] for r in out[part]))
    print("\n== A ==")
    agree = {(a, b): 0 for a in (True, False) for b in (True, False)}
    for r in out["A"]: agree[(r["j1"], r["j2"])] += 1
    print("A n", len(out["A"]), {f"J1{'p' if k[0] else 'F'}J2{'p' if k[1] else 'F'}": v for k, v in agree.items()})
    for r in out["A"]:
        if r["j1"] != r["j2"]: print(f'{r["copy"]:34}\tJ1={"pass" if r["j1"] else "FAIL"}\tJ2={"pass" if r["j2"] else "FAIL"}\t{r["j1_why"][:90]}\t|{r["j2_why"][:80]}')
