from __future__ import annotations

import signal
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from pydantic import ValidationError

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from trading_bot.config import format_validation_error, get_settings
from trading_bot.logging_utils import configure_logging
from trading_bot.risk import RiskEngine
from trading_bot.strategy import Target, equal_weight_targets, fixed_contract_targets

T = TypeVar("T")


@dataclass
class Clients:
    trading: TradingClient
    market_data: StockHistoricalDataClient


class TradingBot:
    def __init__(self) -> None:
        settings = get_settings()
        self.settings = settings
        self.logger = configure_logging(settings.LOG_LEVEL)
        self.clients = Clients(
            trading=TradingClient(
                api_key=settings.ALPACA_API_KEY.get_secret_value(),
                secret_key=settings.ALPACA_SECRET_KEY.get_secret_value(),
                paper=settings.ALPACA_PAPER_TRADING,
            ),
            market_data=StockHistoricalDataClient(
                api_key=settings.ALPACA_API_KEY.get_secret_value(),
                secret_key=settings.ALPACA_SECRET_KEY.get_secret_value(),
            ),
        )
        self.risk = RiskEngine(
            max_orders_per_cycle=settings.MAX_ORDERS_PER_CYCLE,
            kill_switch=settings.KILL_SWITCH,
        )
        self.running = True

    def stop(self, *_args: object) -> None:
        self.logger.info("Stop signal received; shutting down cleanly.")
        self.running = False

    def _with_retry(self, fn: Callable[[], T], retries: int = 3, base_sleep: float = 1.0) -> T:
        last_exc: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                return fn()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                self.logger.warning("Call failed (attempt=%s/%s): %s", attempt, retries, exc)
                time.sleep(base_sleep * attempt)
        raise RuntimeError(f"Operation failed after {retries} attempts") from last_exc

    def _get_stock_prices(self) -> dict[str, float]:
        req = StockLatestQuoteRequest(symbol_or_symbols=self.settings.SYMBOLS)
        quotes = self._with_retry(lambda: self.clients.market_data.get_stock_latest_quote(req))
        prices: dict[str, float] = {}
        for symbol in self.settings.SYMBOLS:
            q = quotes[symbol]
            prices[symbol] = max((float(q.ask_price) + float(q.bid_price)) / 2, 0.01)
        return prices

    def _get_positions(self) -> dict[str, int]:
        positions = self._with_retry(lambda: self.clients.trading.get_all_positions())
        current: dict[str, int] = {}
        for pos in positions:
            current[pos.symbol] = int(float(pos.qty))
        return current

    def _build_targets(self) -> list[Target]:
        account = self._with_retry(lambda: self.clients.trading.get_account())
        equity = float(account.equity)
        stock_prices = self._get_stock_prices()

        targets = equal_weight_targets(
            symbols=self.settings.SYMBOLS,
            prices=stock_prices,
            equity=equity,
            max_total_exposure_pct=self.settings.MAX_TOTAL_EXPOSURE_PCT,
            max_position_notional_usd=self.settings.MAX_POSITION_NOTIONAL_USD,
            aggressive_multiplier=self.settings.AGGRESSIVE_MULTIPLIER,
        )

        if self.settings.ENABLE_OPTIONS and self.settings.OPTION_SYMBOLS:
            option_targets = fixed_contract_targets(
                option_symbols=self.settings.OPTION_SYMBOLS,
                contracts_per_symbol=self.settings.OPTION_CONTRACTS_PER_SYMBOL,
            )
            targets.extend(option_targets)

        return targets

    def _rebalance_cycle(self) -> None:
        targets = self._build_targets()
        current = self._get_positions()
        deltas = self.risk.compute_deltas(current, targets)

        decision = self.risk.evaluate(deltas)
        if not decision.allowed:
            self.logger.warning("Risk gate blocked cycle: %s", decision.reason)
            return

        target_lookup = {t.symbol: t for t in targets}
        for symbol, delta in deltas.items():
            if delta == 0:
                continue
            side = OrderSide.BUY if delta > 0 else OrderSide.SELL
            tif = TimeInForce.GTC if self.settings.ORDER_TIME_IN_FORCE == "gtc" else TimeInForce.DAY
            order = MarketOrderRequest(symbol=symbol, qty=abs(delta), side=side, time_in_force=tif)
            self._with_retry(lambda: self.clients.trading.submit_order(order_data=order))
            asset_class = target_lookup[symbol].asset_class
            self.logger.info(
                "Submitted %s order symbol=%s side=%s qty=%s",
                asset_class,
                symbol,
                side.value,
                abs(delta),
            )

    def run(self) -> int:
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

        if not self.settings.ALPACA_PAPER_TRADING:
            self.logger.warning("LIVE MODE ACTIVE. Validate in paper mode first.")

        if self.settings.ENABLE_OPTIONS:
            if self.settings.OPTION_SYMBOLS:
                self.logger.warning(
                    "Options mode enabled with %s symbols (calls/puts via OCC symbols).",
                    len(self.settings.OPTION_SYMBOLS),
                )
            else:
                self.logger.warning("ENABLE_OPTIONS=true but OPTION_SYMBOLS is empty.")

        while self.running:
            try:
                clock = self._with_retry(lambda: self.clients.trading.get_clock())
                if clock.is_open:
                    self._rebalance_cycle()
                else:
                    self.logger.info("Market is closed; no orders submitted.")
            except Exception as exc:  # noqa: BLE001
                self.logger.exception("Top-level loop failure: %s", exc)
            time.sleep(self.settings.POLL_INTERVAL_SECONDS)

        return 0


def main() -> int:
    try:
        bot = TradingBot()
    except ValidationError as exc:
        logger = configure_logging("ERROR")
        logger.error("Configuration invalid: %s", format_validation_error(exc))
        return 2

    return bot.run()


if __name__ == "__main__":
    sys.exit(main())
