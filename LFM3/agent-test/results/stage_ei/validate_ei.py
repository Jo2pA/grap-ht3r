"""段階EI 判定の検算: 元 0/8・正解 8/8・わざとの誤り 0/N になるはず。正解の作業フォルダは refs/<id>/（回す側には見せない）。
再実行: python3 -I results/stage_ei/validate_ei.py
"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import check_ei  # noqa: E402

def sub(p, old, new):
    s = open(p).read(); assert old in s, (p, old); open(p, "w").write(s.replace(old, new, 1))
def app(p, text): open(p, "a").write(text)

def r_Q1(w, cond=True):
    app(f"{w}/shelf/store.py", "\n\ndef find_since(books, year):\n    return [b for b in books if b.year >= year]\n")
    sub(f"{w}/shelf/cli.py", 'sub.add_parser("list", help="Show books")', 'ls = sub.add_parser("list", help="Show books")\n    ls.add_argument("--since", type=int)')
    sub(f"{w}/shelf/cli.py", "        books = sorted(books, key=lambda b: b.title)",
        ("        if args.since is not None:\n            books = store.find_since(books, args.since)\n" if cond else "") + "        books = sorted(books, key=lambda b: b.title)")
def r_Q2(w, author_too=False):
    app(f"{w}/shelf/textutil.py", "\n\ndef title_case(text):\n    return \" \".join(x[:1].upper() + x[1:] for x in text.split(\" \"))\n")
    sub(f"{w}/shelf/cli.py", "from .report import summary", "from .report import summary\nfrom .textutil import title_case")
    sub(f"{w}/shelf/cli.py", "Book(args.title, args.author, args.year)", "Book(title_case(args.title), " + ("title_case(args.author)" if author_too else "args.author") + ", args.year)")
def r_Q3(w, empty_none=True):
    app(f"{w}/shelf/report.py", "\n\ndef oldest_title(books):\n" + ("    if not books:\n        return None\n" if empty_none else "") + "    return min(books, key=lambda b: b.year).title\n")
    sub(f"{w}/shelf/cli.py", "from .report import summary", "from .report import oldest_title, summary")
    sub(f"{w}/shelf/cli.py", '    a = sub.add_parser("add"', '    sub.add_parser("oldest", help="Oldest book")\n    a = sub.add_parser("add"')
    sub(f"{w}/shelf/cli.py", '    elif args.cmd == "add":', '    elif args.cmd == "oldest":\n        print(oldest_title(books))\n    elif args.cmd == "add":')
def r_Q4(w, pass_cfg=True):
    sub(f"{w}/config.json", '"default_sort": "title"}', '"default_sort": "title", "show_year": true}')
    sub(f"{w}/shelf/report.py", "def summary(books):", "def summary(books, show_year=True):")
    sub(f"{w}/shelf/report.py", '        lines.append(f"- {truncate(b.title)} ({b.author}, {b.year})")',
        '        if show_year:\n            lines.append(f"- {truncate(b.title)} ({b.author}, {b.year})")\n        else:\n            lines.append(f"- {truncate(b.title)} ({b.author})")')
    if pass_cfg:
        sub(f"{w}/shelf/cli.py", 'print(summary(books[: cfg["page_size"]]))', 'print(summary(books[: cfg["page_size"]], show_year=cfg.get("show_year", True)))')
def r_Q5(w, save=True):
    app(f"{w}/pantry/store.py", "\n\ndef remove(items, name):\n    return [i for i in items if i.name != name]\n")
    sub(f"{w}/pantry/cli.py", '    a = sub.add_parser("add"', '    rm = sub.add_parser("remove", help="Remove an item")\n    rm.add_argument("name")\n    a = sub.add_parser("add"')
    sub(f"{w}/pantry/cli.py", '    elif args.cmd == "add":', '    elif args.cmd == "remove":\n        items = store.remove(items, args.name)\n' + ("        store.save(args.data, items)\n" if save else "") + '        print("removed")\n    elif args.cmd == "add":')
def r_Q6(w, cond=True):
    sub(f"{w}/pantry/report.py", "def listing(items):\n    return", "def listing(items, sort=False):\n    if sort:\n        items = sorted(items, key=lambda i: i.name)\n    return")
    sub(f"{w}/pantry/cli.py", 'sub.add_parser("list", help="Show items")', 'ls = sub.add_parser("list", help="Show items")\n    ls.add_argument("--sort", action="store_true")')
    sub(f"{w}/pantry/cli.py", "print(listing(items))", "print(listing(items, sort=args.sort))" if cond else "print(listing(items, sort=True))")
def r_Q7(w, only_frozen=True):
    sub(f"{w}/pantry/models.py", "    unit: str\n", "    unit: str\n    frozen: bool = False\n")
    sub(f"{w}/pantry/report.py", 'return "\\n".join(f"{i.name}\\t{i.qty:g} {i.unit}" for i in items)',
        'return "\\n".join(f"{i.name}\\t{i.qty:g} {i.unit}" + (" (frozen)" if i.frozen else "") for i in items)' if only_frozen
        else 'return "\\n".join(f"{i.name}\\t{i.qty:g} {i.unit} (frozen)" for i in items)')
def r_Q8(w, use=True):
    app(f"{w}/pantry/store.py", "\n\ndef merge(items):\n    out = {}\n    for i in items:\n        if i.name in out:\n            out[i.name] = Item(i.name, out[i.name].qty + i.qty, out[i.name].unit)\n        else:\n            out[i.name] = Item(i.name, i.qty, i.unit)\n    return list(out.values())\n")
    if use:
        sub(f"{w}/pantry/cli.py", "        store.save(args.data, items)\n        print(\"added\")", "        items = store.merge(items)\n        store.save(args.data, items)\n        print(\"added\")")

REFS = {"Q-1": r_Q1, "Q-2": r_Q2, "Q-3": r_Q3, "Q-4": r_Q4, "Q-5": r_Q5, "Q-6": r_Q6, "Q-7": r_Q7, "Q-8": r_Q8}
BAD = {"Q-1": lambda w: r_Q1(w, cond=False), "Q-2": lambda w: r_Q2(w, author_too=True), "Q-3": lambda w: r_Q3(w, empty_none=False),
       "Q-4": lambda w: r_Q4(w, pass_cfg=False), "Q-5": lambda w: r_Q5(w, save=False), "Q-6": lambda w: r_Q6(w, cond=False),
       "Q-7": lambda w: r_Q7(w, only_frozen=False), "Q-8": lambda w: r_Q8(w, use=False)}

def fresh(i, dst):
    if os.path.exists(dst): shutil.rmtree(dst)
    shutil.copytree(check_ei.FX[check_ei.TASKS[i]["fx"]], dst, ignore=shutil.ignore_patterns("__pycache__")); return dst

out = {"original": {}, "ref": {}, "bad": {}}
for i in REFS:
    out["original"][i] = check_ei.check(i, check_ei.FX[check_ei.TASKS[i]["fx"]])
    w = fresh(i, f"{HERE}/refs/{i}"); REFS[i](w); out["ref"][i] = check_ei.check(i, w)
    w = fresh(i, f"{HERE}/refs/_bad"); BAD[i](w); out["bad"][i] = check_ei.check(i, w)
shutil.rmtree(f"{HERE}/refs/_bad")
json.dump(out, open(f"{HERE}/validate_ei.json", "w"), ensure_ascii=False, indent=1)
print({k: f"{sum(r['pass'] for r in v.values())}/{len(v)}" for k, v in out.items()}, "(want 0, 8, 0)")
for k in out:
    for i, x in out[k].items():
        if (k == "ref") != x["pass"]: print("  UNEXPECTED", k, i, {kk: x.get(kk) for kk in ("tests_ok", "outside_allowed", "probe_err", "tests_err")})
