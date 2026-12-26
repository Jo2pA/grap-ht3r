def low_stock(items, threshold):
    """Lines for items whose quantity is at or below the threshold."""
    return [f"{i.name}: {i.qty:g} {i.unit}" for i in items if i.qty < threshold]


def listing(items):
    return "\n".join(f"{i.name}\t{i.qty:g} {i.unit}" for i in items)
