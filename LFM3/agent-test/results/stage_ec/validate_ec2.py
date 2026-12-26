"""段階EC-2 の判定の検算。元の fixture2 は P 8 件とも不合格、正解は 8 件とも合格、わざとの誤りは全部不合格になるはず。正解は refs2/<id>/。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ec/validate_ec2.py
"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import check_ec2 as C  # noqa: E402
FX = C.FIXTURE
def sub(p, a, b):
    s = open(p).read(); assert a in s, (p, a); open(p, "w").write(s.replace(a, b, 1))
def r1(w): sub(f"{w}/config.json", '"low_threshold": 2', '"low_threshold": 3')
def r2(w): sub(f"{w}/pantry/report.py", "i.qty < threshold", "i.qty <= threshold")
def r3(w): sub(f"{w}/pantry/util.py", '"pcs": "pc"}', '"pcs": "pc", "kilogram": "kg", "liter": "l"}')
def r4(w): sub(f"{w}/pantry/models.py", "    unit: str\n", '    unit: str\n    note: str = ""\n')
def r5(w):
    for f in ("pantry/util.py", "pantry/cli.py", "tests/test_pantry.py"):
        p = f"{w}/{f}"; t = open(p).read(); open(p, "w").write(t.replace("parse_qty", "parse_quantity"))
def r6(w):
    s = open(f"{w}/pantry/util.py").read(); head, rest = s.split("\n\ndef normalize_unit(", 1); fn, tail = rest.split("\n\n\ndef parse_qty(", 1)
    open(f"{w}/pantry/units.py", "w").write(head + "\n\n\ndef normalize_unit(" + fn + "\n")
    open(f"{w}/pantry/util.py", "w").write("def parse_qty(" + tail)
    for f in ("pantry/store.py", "pantry/cli.py", "tests/test_pantry.py"):
        p = f"{w}/{f}"; s = open(p).read()
        s = s.replace("from .util import normalize_unit\n", "from .units import normalize_unit\n").replace("from .util import normalize_unit, parse_qty", "from .units import normalize_unit\nfrom .util import parse_qty")
        s = s.replace("from pantry.util import normalize_unit, parse_qty", "from pantry.units import normalize_unit\nfrom pantry.util import parse_qty")
        open(p, "w").write(s)
def r7(w):
    open(f"{w}/pantry/store.py", "a").write("\n\ndef total(items, name):\n    return sum(i.qty for i in items if i.name == name)\n")
    sub(f"{w}/pantry/cli.py", '    a = sub.add_parser("add"', '    t = sub.add_parser("total", help="Total of one item")\n    t.add_argument("name")\n    a = sub.add_parser("add"')
    sub(f"{w}/pantry/cli.py", '    elif args.cmd == "add":', '    elif args.cmd == "total":\n        print(f"{store.total(items, args.name):g}")\n    elif args.cmd == "add":')
def r8(w):
    open(f"{w}/pantry/report.py", "a").write('\n\ndef count_line(items):\n    return f"{len(items)} items"\n')
    sub(f"{w}/pantry/cli.py", "from .report import listing, low_stock", "from .report import count_line, listing, low_stock")
    sub(f"{w}/pantry/cli.py", "        print(listing(items))\n", "        print(listing(items))\n        print(count_line(items))\n")
REFS = {"P-1": r1, "P-2": r2, "P-3": r3, "P-4": r4, "P-5": r5, "P-6": r6, "P-7": r7, "P-8": r8}
def b2(w): sub(f"{w}/pantry/report.py", "i.qty < threshold", "i.qty < threshold + 1")      # 小数で外れる
def b3(w): r3(w); sub(f"{w}/pantry/util.py", '"gram": "g", ', "")                           # 既存を消した
def b5(w): r5(w); open(f"{w}/pantry/util.py", "a").write("\n\nparse_qty = parse_quantity\n")  # 古い名前を残した
def b6(w): r6(w); open(f"{w}/pantry/util.py", "a").write("\n\nfrom .units import normalize_unit\n")  # util から消えていない
def b7(w): r7(w); sub(f"{w}/pantry/cli.py", 'print(f"{store.total(items, args.name):g}")', 'print(f"total: {store.total(items, args.name):g}")')
def b8(w): r8(w); open(f"{w}/README.md", "a").write("\ncount_line added\n")                    # 許されていないファイル
BAD = {"P-2": b2, "P-3": b3, "P-5": b5, "P-6": b6, "P-7": b7, "P-8": b8}
def fresh(d):
    shutil.rmtree(d, ignore_errors=True); shutil.copytree(FX, d, ignore=shutil.ignore_patterns("__pycache__")); return d
out = {"original": {}, "ref": {}, "bad": {}}
for i, f in REFS.items():
    out["original"][i] = C.check(i, FX); w = fresh(f"{HERE}/refs2/{i}"); f(w); out["ref"][i] = C.check(i, w)
for i, f in BAD.items():
    w = fresh(f"{HERE}/refs2/_bad"); f(w); out["bad"][i] = C.check(i, w)
shutil.rmtree(f"{HERE}/refs2/_bad")
json.dump(out, open(f"{HERE}/validate_ec2.json", "w"), ensure_ascii=False, indent=1)
o = sum(x["pass"] for x in out["original"].values()); r = sum(x["pass"] for x in out["ref"].values()); b = sum(x["pass"] for x in out["bad"].values())
print(f"original pass {o}/8 (want 0)  ref pass {r}/8 (want 8)  bad pass {b}/{len(BAD)} (want 0)")
for k in out:
    for i, x in out[k].items():
        if (k == "ref") != x["pass"]: print("  UNEXPECTED", k, i, {kk: x.get(kk) for kk in ("tests_ok", "outside_allowed", "probe_err", "tests_err")})
