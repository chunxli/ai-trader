"""Data fetcher using YFinance."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd
import yfinance as yf


# ── Known symbols ──────────────────────────────────────────────────────
CHINA_ETFS = {
    "沪深300": "510300.SS",
    "hs300": "510300.SS",
    "中证500": "510500.SS",
    "创业板": "159915.SZ",
}


@dataclass
class StockQuote:
    """Single point-in-time quote."""

    symbol: str
    price: float
    change: float
    change_pct: float
    volume: int
    timestamp: datetime


@dataclass
class StockData:
    """Historical OHLCV data for a symbol."""

    symbol: str
    name: str
    currency: str
    df: pd.DataFrame  # columns: Open, High, Low, Close, Volume

    @property
    def latest_price(self) -> float:
        return float(self.df["Close"].iloc[-1])

    @property
    def period_return(self) -> float:
        first = float(self.df["Close"].iloc[0])
        last = float(self.df["Close"].iloc[-1])
        return (last - first) / first

    def tail(self, n: int = 20) -> pd.DataFrame:
        return self.df.tail(n)


def resolve_symbol(symbol: str) -> str:
    """Resolve friendly names to Yahoo Finance symbols."""
    return CHINA_ETFS.get(symbol.lower(), symbol.upper())


def fetch_stock(
    symbol: str,
    period: str = "6mo",
    interval: str = "1d",
) -> StockData:
    """Fetch historical data for a symbol.

    Args:
        symbol: Ticker symbol (e.g. AAPL, 510300.SS)
        period: Data period (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max)
        interval: Data interval (1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo)

    Returns:
        StockData with OHLCV DataFrame
    """
    resolved = resolve_symbol(symbol)
    ticker = yf.Ticker(resolved)
    info = ticker.info

    df = ticker.history(period=period, interval=interval)
    if df.empty:
        raise ValueError(f"No data found for {resolved} (period={period}, interval={interval})")

    # Clean up columns and drop NaN rows
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df = df.dropna(subset=["Close"])
    df.index = pd.to_datetime(df.index)

    if df.empty:
        raise ValueError(f"No valid data for {resolved} after cleaning NaN rows")

    return StockData(
        symbol=resolved,
        name=info.get("shortName", info.get("longName", resolved)),
        currency=info.get("currency", "USD"),
        df=df,
    )


def fetch_quote(symbol: str) -> StockQuote:
    """Fetch a real-time quote for a symbol."""
    resolved = resolve_symbol(symbol)
    ticker = yf.Ticker(resolved)
    info = ticker.info

    price = info.get("regularMarketPrice", info.get("previousClose", 0.0))
    prev_close = info.get("previousClose", price)
    change = price - prev_close
    change_pct = (change / prev_close * 100) if prev_close else 0.0

    return StockQuote(
        symbol=resolved,
        price=price,
        change=change,
        change_pct=change_pct,
        volume=info.get("regularMarketVolume", 0),
        timestamp=datetime.now(),
    )


def fetch_multiple(
    symbols: list[str],
    period: str = "6mo",
    interval: str = "1d",
) -> dict[str, StockData]:
    """Fetch data for multiple symbols."""
    results = {}
    for sym in symbols:
        try:
            results[sym] = fetch_stock(sym, period, interval)
        except Exception:
            continue
    return results
