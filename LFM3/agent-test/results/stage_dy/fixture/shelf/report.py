from .textutil import truncate


def summary(books):
    avg = sum(b.year for b in books) / len(books)
    lines = [f"{len(books)} books, average year {avg:.0f}"]
    for b in books:
        lines.append(f"- {truncate(b.title)} ({b.author}, {b.year})")
    return "\n".join(lines)
