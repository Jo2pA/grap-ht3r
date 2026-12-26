import json

from .models import Item
from .util import normalize_unit


def load(path):
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    return [Item(r["name"], r["qty"], normalize_unit(r["unit"])) for r in rows]


def save(path, items):
    rows = [{"name": i.name, "qty": i.qty, "unit": i.unit} for i in items]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)


def find(items, name):
    return [i for i in items if i.name == name]
