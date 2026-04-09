from __future__ import annotations

from dataclasses import dataclass

from trading_bot.strategy import Target


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    reason: str = ""


class RiskEngine:
    def __init__(self, max_orders_per_cycle: int, kill_switch: bool) -> None:
        self.max_orders_per_cycle = max_orders_per_cycle
        self.kill_switch = kill_switch

    def evaluate(self, desired_changes: dict[str, int]) -> RiskDecision:
        if self.kill_switch:
            return RiskDecision(False, "KILL_SWITCH is enabled.")

        active_orders = len([d for d in desired_changes.values() if d != 0])
        if active_orders > self.max_orders_per_cycle:
            return RiskDecision(False, "Exceeded MAX_ORDERS_PER_CYCLE.")

        return RiskDecision(True, "")

    @staticmethod
    def compute_deltas(current_positions: dict[str, int], targets: list[Target]) -> dict[str, int]:
        deltas: dict[str, int] = {}
        for target in targets:
            current_qty = current_positions.get(target.symbol, 0)
            deltas[target.symbol] = target.quantity - current_qty
        return deltas
