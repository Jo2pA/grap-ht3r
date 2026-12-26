import argparse
import json
import os

from . import store
from .models import Book
from .report import summary

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_config():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    p = argparse.ArgumentParser(prog="shelf")
    p.add_argument("--data", default=os.path.join(HERE, "books.json"))
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="Show books")
    a = sub.add_parser("add", help="Add a book")
    a.add_argument("title")
    a.add_argument("author")
    a.add_argument("year")
    args = p.parse_args(argv)
    books = store.load(args.data)
    cfg = load_config()
    if args.cmd == "list":
        books = sorted(books, key=lambda b: b.title)
        print(summary(books[: cfg["page_size"]]))
    elif args.cmd == "add":
        books.append(Book(args.title, args.author, args.year))
        store.save(args.data, books)
        print("added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
