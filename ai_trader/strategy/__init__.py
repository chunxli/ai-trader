"""AI analysis engine — supports GitHub Copilot and Azure OpenAI."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import Any

import pandas as pd
from openai import AzureOpenAI, OpenAI

from ai_trader.config import AIProviderConfig


class Signal(Enum):
    """Trading signal."""
    STRONG_BUY = "STRONG_BUY"
    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"
    STRONG_SELL = "STRONG_SELL"

    @property
    def emoji(self) -> str:
        return {
            Signal.STRONG_BUY: "🟢🟢",
            Signal.BUY: "🟢",
            Signal.HOLD: "🟡",
            Signal.SELL: "🔴",
            Signal.STRONG_SELL: "🔴🔴",
        }[self]

    @property
    def label(self) -> str:
        return {
            Signal.STRONG_BUY: "强烈买入",
            Signal.BUY: "买入",
            Signal.HOLD: "持有",
            Signal.SELL: "卖出",
            Signal.STRONG_SELL: "强烈卖出",
        }[self]


@dataclass
class AIAnalysis:
    """AI analysis result."""
    signal: Signal
    confidence: float  # 0.0 - 1.0
    reasoning: str
    key_factors: list[str]
    price_target: float | None = None
    stop_loss: float | None = None
    risk_level: str = "medium"  # low, medium, high


def _build_client(config: AIProviderConfig) -> tuple[Any, str]:
    """Build OpenAI-compatible client based on provider."""
    if config.provider == "azure":
        client = AzureOpenAI(
            api_key=config.azure_api_key,
            azure_endpoint=config.azure_endpoint,
            api_version=config.azure_api_version,
        )
        model = config.azure_deployment
    else:
        # GitHub Copilot (OpenAI-compatible)
        client = OpenAI(
            api_key=config.copilot_api_key,
            base_url=config.copilot_endpoint,
        )
        model = config.copilot_model
    return client, model


def _prepare_market_data(df: pd.DataFrame, symbol: str) -> str:
    """Prepare market data summary for AI prompt."""
    recent = df.tail(30)
    latest = recent.iloc[-1]
    prev = recent.iloc[-2] if len(recent) > 1 else latest

    # Calculate basic indicators
    sma_5 = recent["Close"].tail(5).mean()
    sma_10 = recent["Close"].tail(10).mean()
    sma_20 = recent["Close"].tail(20).mean()

    # Volatility
    returns = recent["Close"].pct_change().dropna()
    volatility = returns.std() * 100

    # Volume trend
    avg_vol = recent["Volume"].mean()
    latest_vol = latest["Volume"]

    # Price range
    high_30d = recent["High"].max()
    low_30d = recent["Low"].min()

    return f"""
Symbol: {symbol}
Latest Price: {latest['Close']:.2f}
Previous Close: {prev['Close']:.2f}
Daily Change: {(latest['Close'] - prev['Close']) / prev['Close'] * 100:+.2f}%

30-Day Summary:
- High: {high_30d:.2f}
- Low: {low_30d:.2f}
- Range: {(high_30d - low_30d) / low_30d * 100:.1f}%

Moving Averages:
- SMA(5): {sma_5:.2f} (price {'above' if latest['Close'] > sma_5 else 'below'})
- SMA(10): {sma_10:.2f} (price {'above' if latest['Close'] > sma_10 else 'below'})
- SMA(20): {sma_20:.2f} (price {'above' if latest['Close'] > sma_20 else 'below'})

Volatility (daily): {volatility:.2f}%
Volume: {latest_vol:,.0f} (avg: {avg_vol:,.0f}, {'above' if latest_vol > avg_vol else 'below'} average)

Recent 10 days OHLCV:
{recent.tail(10).to_string()}
"""


SYSTEM_PROMPT = """You are an expert quantitative trading analyst. Analyze the provided market data and give a trading recommendation.

Respond in JSON format ONLY:
{
    "signal": "STRONG_BUY" | "BUY" | "HOLD" | "SELL" | "STRONG_SELL",
    "confidence": 0.0-1.0,
    "reasoning": "Brief analysis explanation",
    "key_factors": ["factor1", "factor2", "factor3"],
    "price_target": number or null,
    "stop_loss": number or null,
    "risk_level": "low" | "medium" | "high"
}

Consider:
- Price trend and momentum
- Moving average crossovers
- Volume patterns
- Support/resistance levels
- Volatility
- Overall market context

Be objective and quantitative. This is for simulation only."""


def analyze(
    symbol: str,
    df: pd.DataFrame,
    config: AIProviderConfig,
) -> AIAnalysis:
    """Run AI analysis on market data."""
    client, model = _build_client(config)
    market_summary = _prepare_market_data(df, symbol)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Analyze this stock:\n{market_summary}"},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )

    text = response.choices[0].message.content or "{}"
    data = json.loads(text)

    return AIAnalysis(
        signal=Signal(data.get("signal", "HOLD")),
        confidence=float(data.get("confidence", 0.5)),
        reasoning=data.get("reasoning", ""),
        key_factors=data.get("key_factors", []),
        price_target=data.get("price_target"),
        stop_loss=data.get("stop_loss"),
        risk_level=data.get("risk_level", "medium"),
    )
