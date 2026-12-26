import re


def slugify(text):
    """Lowercase, replace runs of non-alphanumerics with '-'."""
    s = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return s.lstrip("-")


def truncate(text, length=20):
    """Cut text to length characters, adding '...' when cut."""
    if len(text) <= length:
        return text
    return text[:length] + "..."
