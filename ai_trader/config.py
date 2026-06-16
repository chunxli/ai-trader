"""Configuration for AI Trader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


# ── Paths ──────────────────────────────────────────────────────────────
DATA_DIR = Path.home() / ".ai-trader"
CONFIG_FILE = DATA_DIR / "config.json"
TRADES_FILE = DATA_DIR / "trades.json"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"


# ── AI Provider ────────────────────────────────────────────────────────
class AIProviderConfig(BaseModel):
    """AI provider configuration."""

    provider: Literal["copilot", "azure"] = "copilot"

    # GitHub Copilot
    copilot_api_key: str = ""
    copilot_endpoint: str = "https://api.githubcopilot.com"
    copilot_model: str = "gpt-5.4"

    # Azure OpenAI
    azure_api_key: str = ""
    azure_endpoint: str = ""
    azure_deployment: str = ""
    azure_api_version: str = "2024-12-01-preview"


# ── Trading ────────────────────────────────────────────────────────────
class TradingConfig(BaseModel):
    """Trading simulation configuration."""

    initial_capital: float = 100_000.0
    commission_rate: float = 0.001  # 0.1% per trade
    slippage: float = 0.0005  # 0.05%
    max_position_pct: float = 0.25  # Max 25% of capital per position


# ── App Config ─────────────────────────────────────────────────────────
class AppConfig(BaseModel):
    """Top-level application configuration."""

    ai: AIProviderConfig = Field(default_factory=AIProviderConfig)
    trading: TradingConfig = Field(default_factory=TradingConfig)

    # Default watchlist
    watchlist: list[str] = Field(
        default_factory=lambda: [
            "AAPL",
            "MSFT",
            "NVDA",
            "QQQ",
            "SPY",
            "510300.SS",  # 沪深300 ETF
        ]
    )

    # Data settings
    default_period: str = "6mo"
    default_interval: str = "1d"

    def save(self) -> None:
        """Persist config to disk."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(
            json.dumps(self.model_dump(), indent=2, ensure_ascii=False)
        )

    @classmethod
    def load(cls) -> "AppConfig":
        """Load config from disk, or return defaults."""
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text())
            return cls.model_validate(data)
        return cls()
