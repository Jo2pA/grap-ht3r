"""段階HY 判定の検算: 元 0/4・正解 4/4・わざとの誤り 0/4 になるはず。正解は refs/<id>/ に作る（回す側には見せない）。
正解とわざとの誤りは Claude（Opus 5.5）が書いた。わざとの誤りは「ありそうな落とし方」を 1 つずつ。CLI の確かめ（shelf 用）も並べて出す。
再実行: cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_hy/validate_hy.py
"""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(RES, "stage_cav"))
import check_hy, cli_check  # noqa: E402

def sub(p, old, new):
    s = open(p).read(); assert old in s, (p, old); open(p, "w").write(s.replace(old, new, 1))
def add(p, text): open(p, "a").write(text)

# Y-1: author。bad = 大文字小文字を区別したまま
def r_Y1(w, fold=True):
    if fold: sub(f"{w}/shelf/store.py", "    return [b for b in books if b.author == author]\n", "    return [b for b in books if b.author.lower() == author.lower()]\n")
    sub(f"{w}/shelf/cli.py", '    a.add_argument("year")\n', '    a.add_argument("year")\n    au = sub.add_parser("author", help="Show books by an author")\n    au.add_argument("name")\n')
    sub(f"{w}/shelf/cli.py", '        print("added")\n',
        '        print("added")\n    elif args.cmd == "author":\n        found = sorted(store.find_by_author(books, args.name), key=lambda b: b.year)\n'
        '        if not found:\n            print("no books")\n            return 1\n        print(summary(found))\n')

# Y-2: parse_year。bad = 検査はするが、保存するのは文字列のまま
def r_Y2(w, as_int=True):
    add(f"{w}/shelf/textutil.py", "\n\ndef parse_year(text):\n    t = text.strip()\n    if not (t.isdigit() and 1 <= len(t) <= 4):\n        raise ValueError(\"bad year: \" + text)\n    return int(t)\n")
    sub(f"{w}/shelf/cli.py", "from .report import summary\n", "from .report import summary\nfrom .textutil import parse_year\n")
    sub(f"{w}/shelf/cli.py", "        books.append(Book(args.title, args.author, args.year))\n",
        "        try:\n            year = parse_year(args.year)\n        except ValueError:\n            print(\"year must be a number\")\n            return 2\n"
        + ("        books.append(Book(args.title, args.author, year))\n" if as_int else "        books.append(Book(args.title, args.author, args.year))\n"))

# Y-3: title_width。bad = summary に width は足したが、cli が config を渡さない
def r_Y3(w, pass_cfg=True):
    sub(f"{w}/shelf/report.py", "def summary(books):\n", "def summary(books, width=20):\n")
    sub(f"{w}/shelf/report.py", "{truncate(b.title)}", "{truncate(b.title, width)}")
    if pass_cfg: sub(f"{w}/shelf/cli.py", '        print(summary(books[: cfg["page_size"]]))\n', '        print(summary(books[: cfg["page_size"]], cfg.get("title_width", 20)))\n')

# Y-4: tags。bad = load が tags の無い行で落ちたまま
def r_Y4(w, tolerant=True):
    add(f"{w}/shelf/report.py", "\n\ndef tag_counts(books):\n    counts = {}\n    for b in books:\n        for t in b.tags:\n            counts[t] = counts.get(t, 0) + 1\n    return sorted(counts.items())\n")
    if tolerant: sub(f"{w}/shelf/store.py", 'r["tags"]) for r in rows]', 'r.get("tags", [])) for r in rows]')
    sub(f"{w}/shelf/cli.py", "from .report import summary\n", "from .report import summary, tag_counts\n")
    sub(f"{w}/shelf/cli.py", '    a.add_argument("year")\n', '    a.add_argument("year")\n    sub.add_parser("tags", help="Count books per tag")\n')
    sub(f"{w}/shelf/cli.py", '        print("added")\n', '        print("added")\n    elif args.cmd == "tags":\n        for t, n in tag_counts(books):\n            print(f"{t}\\t{n}")\n')

R = {"Y-1": r_Y1, "Y-2": r_Y2, "Y-3": r_Y3, "Y-4": r_Y4}
BAD = {"Y-1": {"fold": False}, "Y-2": {"as_int": False}, "Y-3": {"pass_cfg": False}, "Y-4": {"tolerant": False}}

def ws_from(kind, tid):
    if kind == "ref":
        d = os.path.join(HERE, "refs", tid); shutil.rmtree(d, ignore_errors=True)
    else:
        d = os.path.join(tempfile.mkdtemp(), "ws")
    shutil.copytree(check_hy.FX["shelf"], d, ignore=shutil.ignore_patterns("__pycache__"))
    if kind == "ref": R[tid](d)
    if kind == "bad": R[tid](d, **BAD[tid])
    return d

if __name__ == "__main__":
    out = {}
    for kind in ("original", "ref", "bad"):
        for tid in check_hy.TASKS:
            w = ws_from(kind, tid); r = check_hy.check(tid, w); c = cli_check.check(w, *cli_check.SHELF)
            out[f"{kind} {tid}"] = {"pass": r["pass"], "tests_ok": r["tests_ok"], "probe_err": r.get("probe_err", ""), "outside": r["outside_allowed"], "cli_ok": c["ok"]}
            print(f"{kind:8} {tid}  pass={r['pass']!s:5} cli={c['ok']!s:5} {r.get('probe_err', '')[:90]} {r['outside_allowed'] or ''}")
    json.dump(out, open(os.path.join(HERE, "validate_hy.json"), "w"), ensure_ascii=False, indent=1)
