UNITS = {"g": "g", "gram": "g", "grams": "g", "kg": "kg", "ml": "ml", "l": "l", "pc": "pc", "pcs": "pc"}


def normalize_unit(unit):
    """Map a unit name to its short form. Unknown units are returned unchanged."""
    return UNITS.get(unit.strip().lower(), unit)


def parse_qty(text):
    """Read a quantity such as '2' or '1.5'."""
    return float(text)
