"""Exact Decimal arithmetic for hypothetical contract risk and sizing."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from ._decimal_math import add, sub, mul, ratio


def decimal(value) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("value must be a finite decimal number") from error
    if not result.is_finite():
        raise ValueError("value must be finite")
    # Guard against impractical exponent/precision inputs that could allocate
    # huge exact integers. Ordinary market prices and money are far smaller.
    if len(result.as_tuple().digits) > 1000 or abs(result.as_tuple().exponent) > 1000:
        raise ValueError("decimal precision or exponent exceeds supported range")
    return result


@dataclass(frozen=True)
class Contract:
    tick_size: Decimal
    tick_value: Decimal

    def __post_init__(self):
        size, value = decimal(self.tick_size), decimal(self.tick_value)
        if size <= 0 or value <= 0:
            raise ValueError("tick_size and tick_value must be positive")
        object.__setattr__(self, "tick_size", size)
        object.__setattr__(self, "tick_value", value)


@dataclass(frozen=True)
class RiskEstimate:
    price_distance: Decimal
    stop_ticks: int
    risk_per_contract: Decimal
    total_risk: Decimal


def estimate_risk(contract: Contract, entry, stop, contracts: int = 1, round_trip_fee=0, slippage_ticks: int = 0) -> RiskEstimate:
    """Estimate stop loss plus per-contract round-trip fees and adverse slippage.

    No prediction of actual fills: stops can slip beyond estimates or gap.
    """
    if type(contracts) is not int or contracts < 0:
        raise ValueError("contracts must be a nonnegative integer")
    if type(slippage_ticks) is not int or slippage_ticks < 0:
        raise ValueError("slippage_ticks must be a nonnegative integer")
    fee = decimal(round_trip_fee)
    distance = sub(decimal(entry), decimal(stop)).copy_abs()
    if distance <= 0 or fee < 0:
        raise ValueError("entry and stop must differ; fees cannot be negative")
    units = ratio(distance, contract.tick_size)
    ticks = -(-units.numerator // units.denominator)
    per_contract = add(mul(contract.tick_value, ticks + slippage_ticks), fee)
    return RiskEstimate(distance, ticks, per_contract, mul(per_contract, contracts))


def max_contracts(contract: Contract, entry, stop, budget, round_trip_fee=0, slippage_ticks: int = 0) -> int:
    """Calculate the integer count fitting a hypothetical cash risk budget."""
    budget = decimal(budget)
    if budget < 0:
        raise ValueError("budget cannot be negative")
    per = estimate_risk(contract, entry, stop, 1, round_trip_fee, slippage_ticks).risk_per_contract
    units = ratio(budget, per)
    return units.numerator // units.denominator
