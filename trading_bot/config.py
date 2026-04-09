from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BotSettings(BaseSettings):
    """Strongly-validated runtime configuration loaded from environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    ALPACA_API_KEY: SecretStr
    ALPACA_SECRET_KEY: SecretStr
    ALPACA_PAPER_TRADING: bool = True

    SYMBOLS: list[str] = Field(default_factory=lambda: ["SPY", "QQQ"])
    ENABLE_OPTIONS: bool = False
    OPTION_SYMBOLS: list[str] = Field(default_factory=list)
    OPTION_CONTRACTS_PER_SYMBOL: int = Field(default=1, ge=1, le=20)

    POLL_INTERVAL_SECONDS: int = Field(default=60, ge=10, le=3600)
    ORDER_TIME_IN_FORCE: Literal["day", "gtc"] = "day"

    MAX_TOTAL_EXPOSURE_PCT: float = Field(default=0.25, gt=0, le=0.75)
    MAX_POSITION_NOTIONAL_USD: float = Field(default=500.0, gt=0)
    AGGRESSIVE_MULTIPLIER: float = Field(default=1.0, gt=0, le=3.0)
    MAX_ORDERS_PER_CYCLE: int = Field(default=5, ge=1, le=100)

    KILL_SWITCH: bool = False
    ALLOW_SHORTING: bool = False

    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("SYMBOLS", mode="before")
    @classmethod
    def normalize_symbols(cls, value: object) -> list[str]:
        return cls._normalize_list(value, field_name="SYMBOLS", required=True)

    @field_validator("OPTION_SYMBOLS", mode="before")
    @classmethod
    def normalize_option_symbols(cls, value: object) -> list[str]:
        # Alpaca option orders use OCC option symbols, e.g. AAPL250117C00200000
        return cls._normalize_list(value, field_name="OPTION_SYMBOLS", required=False)

    @staticmethod
    def _normalize_list(value: object, field_name: str, required: bool) -> list[str]:
        if isinstance(value, str):
            raw = [s.strip().upper() for s in value.split(",") if s.strip()]
        elif isinstance(value, list):
            raw = [str(s).strip().upper() for s in value if str(s).strip()]
        else:
            raise ValueError(f"{field_name} must be a comma-separated string or list.")

        if required and not raw:
            raise ValueError(f"{field_name} must contain at least one symbol.")

        deduped: list[str] = []
        for symbol in raw:
            if symbol not in deduped:
                deduped.append(symbol)
        return deduped


@lru_cache(maxsize=1)
def get_settings() -> BotSettings:
    return BotSettings()


def format_validation_error(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}" for err in exc.errors()
    )
