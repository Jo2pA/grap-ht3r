import argparse
import json
import os

from . import store
from .models import Item
from .report import listing, low_stock
from .util import normalize_unit, parse_qty

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_config():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    p = argparse.ArgumentParser(prog="pantry")
    p.add_argument("--data", default=os.path.join(HERE, "items.json"))
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="Show items")
    sub.add_parser("low", help="Show items that are running out")
    a = sub.add_parser("add", help="Add an item")
    a.add_argument("name")
    a.add_argument("qty")
    a.add_argument("unit")
    args = p.parse_args(argv)
    items = store.load(args.data)
    cfg = load_config()
    if args.cmd == "list":
        print(listing(items))
    elif args.cmd == "low":
        for line in low_stock(items, cfg["low_threshold"]):
            print(line)
    elif args.cmd == "add":
        items.append(Item(args.name, parse_qty(args.qty), normalize_unit(args.unit)))
        store.save(args.data, items)
        print("added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
