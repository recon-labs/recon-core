"""Shared private numeric comparison primitives and absolute tolerance."""

import math
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction


def absolute_tolerance(value: object) -> Decimal | None:
    """Return an exact threshold for a supported explicit policy, or None if invalid."""
    if isinstance(value, Mapping):
        if set(value) != {"type", "value"} or value.get("type") != "absolute":
            return None
        value = value.get("value")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return Decimal(value) if value >= 0 else None
    if isinstance(value, float):
        if not math.isfinite(value) or value < 0:
            return None
        return Decimal(str(value))
    if isinstance(value, Decimal):
        if not value.is_finite() or value < 0:
            return None
        return value
    return None


def _numeric_difference_matches(
    source: int | Decimal | float,
    target: int | Decimal | float,
    difference: int | Decimal | float,
) -> bool:
    """Check the signed difference in the already established numeric domain."""
    if type(source) is int and type(target) is int and type(difference) is int:
        return source - target == difference
    if type(source) is Decimal and type(target) is Decimal and type(difference) is Decimal:
        # Exact even when ambient Decimal precision is low.
        return Fraction(source) - Fraction(target) == Fraction(difference)
    if type(source) is float and type(target) is float and type(difference) is float:
        return source - target == difference
    return False
