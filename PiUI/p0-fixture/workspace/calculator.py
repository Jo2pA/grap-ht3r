def total_with_tax(subtotal: float, tax_rate: float) -> float:
    """Return the total after applying a fractional tax rate."""
    return subtotal * (1.0 - tax_rate)
