"""段階DY 判定の検算（checker-design: 既知の量で計測器を確かめる）。
  - 元の fixture: 15 件とも不合格になるはず
  - Claude の正解（REFS、ここで fixture の写しに当てる）: 15 件とも合格になるはず
  - わざとの誤り（BAD）: すべて不合格になるはず
正解の作業フォルダは refs/<id>/ に残す（回す側には見せない）。
再実行: python3 -I results/stage_dy/validate_checks.py
"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_dy  # noqa: E402

FX = check_dy.FIXTURE


def sub(path, old, new, count=1):
    s = open(path).read()
    assert old in s, (path, old)
    open(path, "w").write(s.replace(old, new, count))


def r_T1_1(w): sub(f"{w}/config.json", '"page_size": 10', '"page_size": 25')
def r_T1_2(w): open(f"{w}/README.md", "a").write("\n## License\n\nMIT\n")
def r_T1_3(w): sub(f"{w}/shelf/textutil.py", "length=20", "length=30")
def r_T1_4(w): sub(f"{w}/shelf/models.py", "tags: list = field(default_factory=list)\n",
                   'tags: list = field(default_factory=list)\n    isbn: str = ""\n')
def r_T1_5(w): sub(f"{w}/shelf/cli.py", 'help="Show books"', 'help="List all books"')
def r_T2_1(w): sub(f"{w}/shelf/store.py", "b.author == author", "b.author.lower() == author.lower()")
def r_T2_2(w): sub(f"{w}/shelf/report.py", "    avg =", '    if not books:\n        return "No books."\n    avg =')
def r_T2_3(w): sub(f"{w}/shelf/textutil.py", 's.lstrip("-")', 's.strip("-")')
def r_T2_4(w): sub(f"{w}/shelf/store.py", 'r["tags"]', 'r.get("tags", [])')
def r_T2_5(w): sub(f"{w}/shelf/cli.py", "args.title, args.author, args.year", "args.title, args.author, int(args.year)")
def r_T3_1(w):
    open(f"{w}/shelf/store.py", "a").write("\n\ndef find_by_tag(books, tag):\n    return [b for b in books if tag in b.tags]\n")
    sub(f"{w}/shelf/cli.py", 'sub.add_parser("list", help="Show books")',
        'ls = sub.add_parser("list", help="Show books")\n    ls.add_argument("--tag")')
    sub(f"{w}/shelf/cli.py", "books = sorted(books, key=lambda b: b.title)",
        "if args.tag:\n            books = store.find_by_tag(books, args.tag)\n        books = sorted(books, key=lambda b: b.title)")
def r_T3_2(w):
    sub(f"{w}/shelf/textutil.py", "def truncate(", "def shorten(")
    sub(f"{w}/shelf/report.py", "import truncate", "import shorten")
    sub(f"{w}/shelf/report.py", "{truncate(", "{shorten(")
def r_T3_3(w):
    sub(f"{w}/shelf/cli.py", "key=lambda b: b.title", 'key=lambda b: getattr(b, cfg["default_sort"])')
    sub(f"{w}/shelf/cli.py", "        books = sorted(", "        books = sorted(")
    # cfg は list の前に読まれている
    sub(f"{w}/config.json", '"default_sort": "title"', '"default_sort": "year"')
def r_T3_4(w):
    src = open(f"{w}/shelf/textutil.py").read()
    head, rest = src.split("def truncate(", 1)
    open(f"{w}/shelf/slug.py", "w").write(head.rstrip() + "\n")
    open(f"{w}/shelf/textutil.py", "w").write("def truncate(" + rest)
    sub(f"{w}/shelf/store.py", "from .textutil import slugify", "from .slug import slugify")
    sub(f"{w}/tests/test_basic.py", "from shelf.textutil import slugify", "from shelf.slug import slugify")
def r_T3_5(w):
    open(f"{w}/shelf/report.py", "a").write(
        "\n\ndef count_by_author(books):\n    c = {}\n    for b in books:\n        c[b.author] = c.get(b.author, 0) + 1\n    return c\n")
    sub(f"{w}/shelf/cli.py", "from .report import summary", "from .report import count_by_author, summary")
    sub(f"{w}/shelf/cli.py", 'a = sub.add_parser("add"', 'sub.add_parser("stats", help="Count by author")\n    a = sub.add_parser("add"')
    sub(f"{w}/shelf/cli.py", '    elif args.cmd == "add":',
        '    elif args.cmd == "stats":\n        for k, v in sorted(count_by_author(books).items()):\n            print(f"{k}: {v}")\n    elif args.cmd == "add":')

REFS = {k.replace("r_", "").replace("_", "-"): v for k, v in dict(globals()).items() if k.startswith("r_T")}


def b_T1_2(w):  # 前の行も変えた
    r_T1_2(w); sub(f"{w}/README.md", "A tiny book list.", "A small book list.")
def b_T2_1(w):  # 許されていないファイルも変えた
    r_T2_1(w); sub(f"{w}/README.md", "# shelf", "# Shelf")
def b_T2_2(w):  # 1 冊以上の出力まで変えた
    r_T2_2(w); sub(f"{w}/shelf/report.py", "books, average", "books; average")
def b_T3_2(w):  # 古い名前を残した
    r_T3_2(w); open(f"{w}/shelf/textutil.py", "a").write("\n\ntruncate = shorten\n")
def b_T3_4(w):  # 移動でなく複製
    r_T3_4(w); open(f"{w}/shelf/textutil.py", "w").write(open(f"{FX}/shelf/textutil.py").read())
def b_T3_3(w):  # config を変えただけで、コードは title 固定のまま
    sub(f"{w}/config.json", '"default_sort": "title"', '"default_sort": "year"')
def b_T3_5(w):  # 関数だけ足して stats を足していない
    open(f"{w}/shelf/report.py", "a").write(
        "\n\ndef count_by_author(books):\n    c = {}\n    for b in books:\n        c[b.author] = c.get(b.author, 0) + 1\n    return c\n")
def b_T2_3(w):  # 先頭のハイフンを残すように変えてしまった
    sub(f"{w}/shelf/textutil.py", 's.lstrip("-")', 's.rstrip("-")')

BAD = {k.replace("b_", "").replace("_", "-"): v for k, v in dict(globals()).items() if k.startswith("b_T")}


def fresh(dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(FX, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def main():
    out = {"original": {}, "ref": {}, "bad": {}}
    ids = [t["id"] for t in json.load(open(f"{HERE}/tasks.json"))["tasks"]]
    for i in ids:
        out["original"][i] = check_dy.check(i, FX)
        w = fresh(f"{HERE}/refs/{i}")
        REFS[i](w)
        out["ref"][i] = check_dy.check(i, w)
    scratch = f"{HERE}/refs/_bad"
    for i, f in BAD.items():
        w = fresh(scratch)
        f(w)
        out["bad"][i] = check_dy.check(i, w)
    shutil.rmtree(scratch)
    json.dump(out, open(f"{HERE}/validate_checks.json", "w"), ensure_ascii=False, indent=1)
    o = sum(r["pass"] for r in out["original"].values())
    r = sum(r["pass"] for r in out["ref"].values())
    b = sum(r["pass"] for r in out["bad"].values())
    print(f"original pass {o}/{len(ids)} (want 0)  ref pass {r}/{len(ids)} (want {len(ids)})  bad pass {b}/{len(BAD)} (want 0)")
    for k in ("original", "ref", "bad"):
        for i, x in out[k].items():
            if (k == "ref") != x["pass"]:
                print("  UNEXPECTED", k, i, {kk: x.get(kk) for kk in ("tests_ok", "outside_allowed", "probe_err", "tests_err")})


if __name__ == "__main__":
    main()
