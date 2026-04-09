import unittest

from trading_bot.risk import RiskEngine
from trading_bot.strategy import Target, equal_weight_targets, fixed_contract_targets


class StrategyRiskTests(unittest.TestCase):
    def test_equal_weight_targets_non_negative(self) -> None:
        targets = equal_weight_targets(
            symbols=["SPY", "QQQ"],
            prices={"SPY": 500.0, "QQQ": 400.0},
            equity=10_000.0,
            max_total_exposure_pct=0.25,
            max_position_notional_usd=500.0,
            aggressive_multiplier=2.0,
        )
        self.assertEqual(len(targets), 2)
        self.assertTrue(all(t.quantity >= 0 for t in targets))

    def test_fixed_contract_targets(self) -> None:
        targets = fixed_contract_targets(
            option_symbols=["AAPL250117C00200000", "AAPL250117P00180000"],
            contracts_per_symbol=2,
        )
        self.assertEqual(len(targets), 2)
        self.assertEqual(targets[0].asset_class, "option")
        self.assertEqual(targets[0].quantity, 2)

    def test_risk_engine_order_cap(self) -> None:
        risk = RiskEngine(max_orders_per_cycle=1, kill_switch=False)
        decision = risk.evaluate({"SPY": 10, "QQQ": 5})
        self.assertFalse(decision.allowed)

    def test_compute_deltas(self) -> None:
        deltas = RiskEngine.compute_deltas(
            current_positions={"SPY": 1},
            targets=[Target(symbol="SPY", quantity=3), Target(symbol="QQQ", quantity=2)],
        )
        self.assertEqual(deltas, {"SPY": 2, "QQQ": 2})


if __name__ == "__main__":
    unittest.main()
