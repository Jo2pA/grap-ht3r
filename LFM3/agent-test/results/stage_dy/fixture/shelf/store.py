import json

from .models import Book
from .textutil import slugify


def load(path):
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    return [Book(r["title"], r["author"], r["year"], r["tags"]) for r in rows]


def save(path, books):
    rows = [{"title": b.title, "author": b.author, "year": b.year, "tags": b.tags}
            for b in books]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)


def book_id(book):
    return slugify(book.title)


def find_by_author(books, author):
    return [b for b in books if b.author == author]
