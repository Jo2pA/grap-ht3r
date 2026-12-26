"""段階EB の新しい課題の判定の検算（既知の量で計測器を確かめる）。元の fixture は 5 件とも不合格、正解は 5 件とも合格、わざとの誤りは全部不合格になるはず。
正解の作業フォルダは refs/<id>/ に残す（回す側には見せない、作業フォルダは dy_ws/EB/ に置く）。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_eb/validate_eb.py
"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import check_eb  # noqa: E402
FX = check_eb.check_dy.FIXTURE

def sub(path, old, new):
    s = open(path).read(); assert old in s, (path, old); open(path, "w").write(s.replace(old, new, 1))

def r_H_1(w): sub(f"{w}/shelf/report.py", 'f"{len(books)} books, average year {avg:.0f}"', 'f"{len(books)} books (average year {avg:.0f})"')
def r_H_2(w): open(f"{w}/shelf/store.py", "a").write("\n\ndef find_by_title(books, text):\n    return [b for b in books if text.lower() in b.title.lower()]\n")
def r_H_3(w):
    sub(f"{w}/shelf/report.py", "def summary(", "def render_summary(")
    sub(f"{w}/shelf/cli.py", "from .report import summary", "from .report import render_summary")
    sub(f"{w}/shelf/cli.py", "print(summary(", "print(render_summary(")
    sub(f"{w}/tests/test_basic.py", "from shelf.report import summary", "from shelf.report import render_summary")
    sub(f"{w}/tests/test_basic.py", "out = summary(", "out = render_summary(")
def r_H_4(w):
    s = open(f"{w}/shelf/store.py").read(); head, fn = s.split("\n\ndef find_by_author(", 1)
    open(f"{w}/shelf/store.py", "w").write(head + "\n")
    open(f"{w}/shelf/search.py", "w").write("def find_by_author(" + fn)
    sub(f"{w}/tests/test_basic.py", "from shelf import store\n", "from shelf import search, store\n")
    sub(f"{w}/tests/test_basic.py", "store.find_by_author(", "search.find_by_author(")
def r_H_5(w):
    sub(f"{w}/shelf/cli.py", '    a = sub.add_parser("add"', '    sub.add_parser("count", help="Count books")\n    a = sub.add_parser("add"')
    sub(f"{w}/shelf/cli.py", '    elif args.cmd == "add":', '    elif args.cmd == "count":\n        print(len(books))\n    elif args.cmd == "add":')
    sub(f"{w}/README.md", '    python3 -m shelf.cli add "Title" "Author" 2001\n', '    python3 -m shelf.cli add "Title" "Author" 2001\n    python3 -m shelf.cli count\n')
REFS = {"H-1": r_H_1, "H-2": r_H_2, "H-3": r_H_3, "H-4": r_H_4, "H-5": r_H_5}

def b1(w): r_H_1(w); sub(f"{w}/shelf/report.py", '- {truncate(b.title)}', '* {truncate(b.title)}')       # 2 行目からも変えた
def b2(w): open(f"{w}/shelf/store.py", "a").write("\n\ndef find_by_title(books, text):\n    return [b for b in books if text in b.title]\n")  # 大文字小文字を区別
def b3(w): r_H_3(w); open(f"{w}/shelf/report.py", "a").write("\n\nsummary = render_summary\n")       # 古い名前を残した
def b4(w): r_H_4(w); open(f"{w}/shelf/store.py", "a").write("\n\ndef find_by_author(books, author):\n    return [b for b in books if b.author == author]\n")  # 複製
def b4b(w): r_H_4(w); open(f"{w}/README.md", "a").write("\nsearch.py added\n")                     # 許されていないファイル
def b5(w): r_H_5(w); sub(f"{w}/README.md", "    python3 -m shelf.cli count\n", "python3 -m shelf.cli count\n")  # 字下げ違い
def b5b(w): r_H_5(w); sub(f"{w}/shelf/cli.py", "print(len(books))", 'print(f"{len(books)} books")')     # 数字だけでない
BAD = {"H-1": [b1], "H-2": [b2], "H-3": [b3], "H-4": [b4, b4b], "H-5": [b5, b5b]}

def fresh(dst):
    shutil.rmtree(dst, ignore_errors=True); shutil.copytree(FX, dst, ignore=shutil.ignore_patterns("__pycache__")); return dst

out = {"original": {}, "ref": {}, "bad": {}}
for i, f in REFS.items():
    out["original"][i] = check_eb.check(i, FX)
    w = fresh(f"{HERE}/refs/{i}"); f(w); out["ref"][i] = check_eb.check(i, w)
for i, fs in BAD.items():
    for f in fs:
        w = fresh(f"{HERE}/refs/_bad"); f(w); out["bad"][f"{i}:{f.__name__}"] = check_eb.check(i, w)
shutil.rmtree(f"{HERE}/refs/_bad")
json.dump(out, open(f"{HERE}/validate_eb.json", "w"), ensure_ascii=False, indent=1)
o = sum(x["pass"] for x in out["original"].values()); r = sum(x["pass"] for x in out["ref"].values()); b = sum(x["pass"] for x in out["bad"].values())
print(f"original pass {o}/5 (want 0)  ref pass {r}/5 (want 5)  bad pass {b}/{len(out['bad'])} (want 0)")
for k in out:
    for i, x in out[k].items():
        if (k == "ref") != x["pass"]:
            print("  UNEXPECTED", k, i, {kk: x.get(kk) for kk in ("tests_ok", "outside_allowed", "probe_err", "tests_err")})
