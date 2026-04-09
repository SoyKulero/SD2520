# SD2520

## Secure Alpaca Trading Bot (production-oriented template)

This repo includes a structured Alpaca trading bot with security-first defaults and operational controls inspired by common enterprise practices (validated config, least-privilege secret handling, risk gates, retry logic, and structured logs).

> **Important:** This is software infrastructure, not financial advice. Start in paper trading and validate behavior before any live deployment.

## Can it trade calls and puts?

Yes. The bot now supports options using Alpaca-compatible **OCC option symbols** when `ENABLE_OPTIONS=true` and `OPTION_SYMBOLS` is populated (for example, one call and one put symbol). It submits market orders for those contracts during market hours using the same risk gate pipeline. Keep this in paper mode first. 

## Architecture

- `trading_bot/config.py`
  - Typed configuration using `pydantic-settings`
  - Environment-only secrets and strict bounds validation
- `trading_bot/bot.py`
  - Main loop + Alpaca integration
  - Retry wrapper for API calls
  - Market-hours execution only
  - Equity + options target build path
- `trading_bot/risk.py`
  - Risk engine and cycle gate checks
- `trading_bot/strategy.py`
  - Strategy logic (equal-weight equity targets + fixed option contract targets)
- `trading_bot/logging_utils.py`
  - JSON logging for operational observability

## Setup

```bash
cp .env.example .env
```

Populate `.env` with your real Alpaca credentials.

Run manually:

```bash
./scripts/run_bot_twice_week.sh
```

## Automation (twice weekly)

Example cron schedule (Monday + Thursday 9:31 AM ET):

```cron
31 9 * * 1,4 cd /workspace/SD2520 && /workspace/SD2520/scripts/run_bot_twice_week.sh >> /workspace/SD2520/bot.log 2>&1
```

If your host uses UTC, convert the schedule accordingly.

## Security and operational guardrails

- Credentials are loaded from environment variables and never hard-coded.
- Config validation blocks unsafe or malformed startup values.
- Runtime risk controls:
  - `MAX_TOTAL_EXPOSURE_PCT`
  - `MAX_POSITION_NOTIONAL_USD`
  - `MAX_ORDERS_PER_CYCLE`
  - `KILL_SWITCH`
- Structured JSON logs for centralized monitoring.

## About aggressive trading

This template supports higher risk through `AGGRESSIVE_MULTIPLIER`, but still enforces hard caps intentionally to reduce catastrophic failure modes from API glitches, configuration mistakes, or unexpected market conditions.
