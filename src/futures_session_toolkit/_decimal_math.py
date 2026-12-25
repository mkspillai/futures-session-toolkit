"""Exact finite Decimal arithmetic for monetary amounts and tick boundaries.

Ratios such as expectancy are deliberately rounded by the caller's Decimal
context. Finite sums, differences and products must not silently round.
"""
from decimal import Decimal, localcontext
from fractions import Fraction


def add(a: Decimal, b: Decimal) -> Decimal:
    # Enough digits for every integer/fractional place plus a carry.
    places = min(a.as_tuple().exponent, b.as_tuple().exponent)
    precision = max(a.adjusted(), b.adjusted()) - places + 2
    with localcontext() as ctx:
        ctx.prec = max(1, precision)
        return a + b


def sub(a: Decimal, b: Decimal) -> Decimal:
    return add(a, b.copy_negate())


def mul(a: Decimal, b: Decimal | int) -> Decimal:
    b = Decimal(b)
    with localcontext() as ctx:
        ctx.prec = len(a.as_tuple().digits) + len(b.as_tuple().digits)
        return a * b


def ratio(a: Decimal, b: Decimal) -> Fraction:
    return Fraction(a) / Fraction(b)


def ticks_exact(price: Decimal, tick: Decimal) -> int:
    units = ratio(price, tick)
    if units.denominator != 1:
        raise ValueError("all input OHLC prices must align to contract tick_size")
    return units.numerator
