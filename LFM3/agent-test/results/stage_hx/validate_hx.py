"""段階HX 判定の検算: 元 0/4・正解 4/4・わざとの誤り 0/4 になるはず。正解は refs/<id>/ に作る（回す側には見せない）。
正解とわざとの誤りは Claude（Opus 5.5）が書いた。わざとの誤りは「ありそうな落とし方」を 1 つずつ。CLI の確かめ（stage_cav/cli_check.py）も並べて出す。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hx/validate_hx.py
"""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(RES, "stage_cav"))
import check_hx, cli_check  # noqa: E402

def sub(p, old, new):
    s = open(p).read(); assert old in s, (p, old); open(p, "w").write(s.replace(old, new, 1))
def put(p, text): open(p, "w").write(text)
def add(p, text): open(p, "a").write(text)

# H-1: remove。bad = 元のリストから消してしまう（その場で書き換え）
def r_H1(w, copy=True):
    add(f"{w}/pantry/store.py", "\n\ndef remove(items, name):\n" + ("    return [i for i in items if i.name != name]\n" if copy else
        "    for i in [i for i in items if i.name == name]:\n        items.remove(i)\n    return items\n"))
    sub(f"{w}/pantry/cli.py", '    a.add_argument("unit")\n', '    a.add_argument("unit")\n    r = sub.add_parser("remove", help="Remove an item")\n    r.add_argument("name")\n')
    sub(f"{w}/pantry/cli.py", '        print("added")\n',
        '        print("added")\n    elif args.cmd == "remove":\n        left = store.remove(items, args.name)\n'
        '        n = len(items) - len(left)\n        if n == 0:\n            print("not found")\n            return 1\n'
        '        store.save(args.data, left)\n        print(f"removed {n}")\n')

# H-2: config.py。bad = ファイルが無いときに落ちる
def r_H2(w, missing_ok=True):
    put(f"{w}/pantry/config.py", "import json\nimport os\n\nDEFAULTS = {\"low_threshold\": 2, \"currency\": \"JPY\"}\n\n\n"
        "def load_config(path):\n" + ("    if not os.path.exists(path):\n        return dict(DEFAULTS)\n" if missing_ok else "") +
        "    with open(path, encoding=\"utf-8\") as f:\n        cfg = json.load(f)\n    return {**DEFAULTS, **cfg}\n")
    sub(f"{w}/pantry/cli.py", 'def load_config():\n    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:\n        return json.load(f)\n\n\n', "")
    sub(f"{w}/pantry/cli.py", "from . import store\n", "from . import store\nfrom .config import load_config\n")
    sub(f"{w}/pantry/cli.py", "    cfg = load_config()\n", '    cfg = load_config(os.path.join(HERE, "config.json"))\n')

# H-3: total。bad = l を ml に直し忘れる
def r_H3(w, liter=True):
    add(f"{w}/pantry/util.py", "\n\ndef to_base(qty, unit):\n    if unit == \"kg\":\n        return qty * 1000, \"g\"\n"
        + ("    if unit == \"l\":\n        return qty * 1000, \"ml\"\n" if liter else "") + "    return qty, unit\n")
    put(f"{w}/pantry/report.py", open(f"{w}/pantry/report.py").read().replace("def low_stock", "from .util import to_base\n\n\ndef low_stock", 1) +
        "\n\ndef totals(items):\n    sums = {}\n    for i in items:\n        q, u = to_base(i.qty, i.unit)\n        sums[u] = sums.get(u, 0) + q\n"
        "    return [f\"{u}\\t{sums[u]:g}\" for u in sorted(sums)]\n")
    sub(f"{w}/pantry/cli.py", "from .report import listing, low_stock\n", "from .report import listing, low_stock, totals\n")
    sub(f"{w}/pantry/cli.py", '    a.add_argument("unit")\n', '    a.add_argument("unit")\n    sub.add_parser("total", help="Totals by unit")\n')
    sub(f"{w}/pantry/cli.py", '        print("added")\n', '        print("added")\n    elif args.cmd == "total":\n        for line in totals(items):\n            print(line)\n')

# H-4: load を強く。bad = 負の qty を見ない
def r_H4(w, neg=True):
    sub(f"{w}/pantry/store.py", "from .util import normalize_unit\n", "from .util import normalize_unit, parse_qty\n")
    sub(f"{w}/pantry/store.py", '    return [Item(r["name"], r["qty"], normalize_unit(r["unit"])) for r in rows]\n',
        "    items = []\n    for r in rows:\n        qty = r[\"qty\"]\n        if isinstance(qty, str):\n            qty = parse_qty(qty)\n"
        + ("        if qty < 0:\n            raise ValueError(f\"negative qty: {r['name']}\")\n" if neg else "") +
        "        items.append(Item(r[\"name\"], qty, normalize_unit(r.get(\"unit\", \"pc\"))))\n    return items\n")
    add(f"{w}/tests/test_pantry.py", "\n\nimport json\nimport tempfile\n\n\nclass Robust(unittest.TestCase):\n"
        "    def load(self, rows):\n        p = os.path.join(tempfile.mkdtemp(), \"x.json\")\n        json.dump(rows, open(p, \"w\"))\n        return store.load(p)\n\n"
        "    def test_missing_unit(self):\n        self.assertEqual(self.load([{\"name\": \"a\", \"qty\": 1}])[0].unit, \"pc\")\n\n"
        "    def test_string_qty(self):\n        self.assertEqual(self.load([{\"name\": \"a\", \"qty\": \"1.5\", \"unit\": \"g\"}])[0].qty, 1.5)\n\n"
        + ("    def test_negative_qty(self):\n        with self.assertRaises(ValueError):\n            self.load([{\"name\": \"a\", \"qty\": -1, \"unit\": \"g\"}])\n" if neg else
           "    def test_negative_qty(self):\n        pass\n"))

R = {"H-1": r_H1, "H-2": r_H2, "H-3": r_H3, "H-4": r_H4}
BAD = {"H-1": {"copy": False}, "H-2": {"missing_ok": False}, "H-3": {"liter": False}, "H-4": {"neg": False}}

def ws_from(kind, tid):
    if kind == "ref":
        d = os.path.join(HERE, "refs", tid); shutil.rmtree(d, ignore_errors=True)
    else:
        d = os.path.join(tempfile.mkdtemp(), "ws")
    shutil.copytree(check_hx.FX["pantry"], d, ignore=shutil.ignore_patterns("__pycache__"))
    if kind == "ref": R[tid](d)
    if kind == "bad": R[tid](d, **BAD[tid])
    return d

if __name__ == "__main__":
    out = {}
    for kind in ("original", "ref", "bad"):
        for tid in check_hx.TASKS:
            w = ws_from(kind, tid); r = check_hx.check(tid, w); c = cli_check.check(w)
            out[f"{kind} {tid}"] = {"pass": r["pass"], "tests_ok": r["tests_ok"], "probe_err": r.get("probe_err", ""), "outside": r["outside_allowed"], "cli_ok": c["ok"]}
            print(f"{kind:8} {tid}  pass={r['pass']!s:5} cli={c['ok']!s:5} {r.get('probe_err', '')[:90]} {r['outside_allowed'] or ''}")
    json.dump(out, open(os.path.join(HERE, "validate_hx.json"), "w"), ensure_ascii=False, indent=1)
