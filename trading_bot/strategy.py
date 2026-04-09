from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Target:
    symbol: str
    quantity: int
    asset_class: Literal["equity", "option"] = "equity"


def equal_weight_targets(
    symbols: list[str],
    prices: dict[str, float],
    equity: float,
    max_total_exposure_pct: float,
    max_position_notional_usd: float,
    aggressive_multiplier: float,
) -> list[Target]:
    total_notional = equity * max_total_exposure_pct * aggressive_multiplier
    capped_per_symbol = min(total_notional / len(symbols), max_position_notional_usd * aggressive_multiplier)

    targets: list[Target] = []
    for symbol in symbols:
        px = max(prices[symbol], 0.01)
        qty = math.floor(capped_per_symbol / px)
        targets.append(Target(symbol=symbol, quantity=max(0, qty), asset_class="equity"))
    return targets


def fixed_contract_targets(option_symbols: list[str], contracts_per_symbol: int) -> list[Target]:
    return [
        Target(symbol=symbol, quantity=contracts_per_symbol, asset_class="option")
        for symbol in option_symbols
    ]
