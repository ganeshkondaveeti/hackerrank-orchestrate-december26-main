"""Shared numeric helpers. Values keep exact fractions until they are rounded for a check."""

from __future__ import annotations

import math
import re
from fractions import Fraction


MONEY_TOL = 0.005
VALUE_TOL = 0.01


def exact(x: float | int) -> Fraction:
    """Exact decimal of a number read from JSON or SQLite (``0.1`` becomes 1/10)."""
    if isinstance(x, bool) or x is None:
        raise TypeError(x)
    return Fraction(repr(x)) if isinstance(x, float) else Fraction(x)


def r2(x: float | int | None) -> float | None:
    return None if x is None else round(float(x), 2)


def close(left: float | int | None, right: float | int | None, tol: float = VALUE_TOL) -> bool:
    """Both sides rounded to 2 decimals, then compared within ``tol``."""
    if left is None or right is None:
        return left is None and right is None
    return abs(float(r2(left)) - float(r2(right))) <= tol + 1e-9


def money_close(left: float | int | None, right: float | int | None, tol: float = MONEY_TOL) -> bool:
    if left is None or right is None:
        return left is None and right is None
    return abs(float(left) - float(right)) <= tol + 1e-9


def whole_dollars(amount: float) -> bool:
    return math.isclose(amount, round(amount), abs_tol=1e-9) and amount >= 0


def floor_dollars(amount: Fraction | float) -> int:
    return math.floor(Fraction(amount) + Fraction(1, 10**9))


def meets(rate: Fraction, operator: str, limit: float) -> bool:
    bound = exact(limit)
    return rate <= bound if operator == "<=" else rate >= bound


_MONEY_RE = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)")
_PCT_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*%")


def dollar_numbers(text: str) -> list[float]:
    return [float(match.group(1).replace(",", "")) for match in _MONEY_RE.finditer(text or "")]


def percent_numbers(text: str) -> list[float]:
    return [float(match.group(1).replace(",", "")) for match in _PCT_RE.finditer(text or "")]


_SCALE_RE = re.compile(r"per\s+\$\s*(\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)
_PLAIN_RE = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w])")


def figures(text: str) -> list[float]:
    """Dollar and percent figures, without a scale such as "per $100" (a unit, not a claim)."""
    scale = {float(m.group(1).replace(",", "")) for m in _SCALE_RE.finditer(text or "")}
    dollars = dollar_numbers(text)
    for value in scale:
        if value in dollars:
            dollars.remove(value)
    return dollars + percent_numbers(text)


def plain_numbers(text: str) -> list[float]:
    """Every number written in the text, with or without a unit (the request's own figures)."""
    return [float(m.group(1).replace(",", "")) for m in _PLAIN_RE.finditer(text or "")]


def claim_numbers(text: str) -> list[float]:
    """Every number a claim states, without a scale such as "per $100" (a unit, not a claim)."""
    numbers = plain_numbers(text)
    for value in {float(m.group(1).replace(",", "")) for m in _SCALE_RE.finditer(text or "")}:
        if value in numbers:
            numbers.remove(value)
    return numbers
