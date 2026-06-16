"""Technical indicators for stock analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, period: int) -> pd.Series:
    """Simple Moving Average."""
    return series.rolling(window=period, min_periods=1).mean()


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=period, adjust=False).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()

    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD (Moving Average Convergence Divergence).

    Returns:
        (macd_line, signal_line, histogram)
    """
    ema_fast = ema(series, fast)
    ema_slow = ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def bollinger_bands(
    series: pd.Series,
    period: int = 20,
    num_std: float = 2.0,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bollinger Bands.

    Returns:
        (upper_band, middle_band, lower_band)
    """
    middle = sma(series, period)
    std = series.rolling(window=period, min_periods=1).std()
    upper = middle + num_std * std
    lower = middle - num_std * std
    return upper, middle, lower


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range."""
    high = df["High"]
    low = df["Low"]
    close = df["Close"]

    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return true_range.rolling(window=period, min_periods=1).mean()


def stochastic(
    df: pd.DataFrame,
    k_period: int = 14,
    d_period: int = 3,
) -> tuple[pd.Series, pd.Series]:
    """Stochastic Oscillator.

    Returns:
        (%K, %D)
    """
    low_min = df["Low"].rolling(window=k_period, min_periods=1).min()
    high_max = df["High"].rolling(window=k_period, min_periods=1).max()
    k = 100 * (df["Close"] - low_min) / (high_max - low_min)
    d = k.rolling(window=d_period, min_periods=1).mean()
    return k, d


def vwap(df: pd.DataFrame) -> pd.Series:
    """Volume Weighted Average Price (intraday)."""
    typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
    cum_vol = df["Volume"].cumsum()
    cum_tp_vol = (typical_price * df["Volume"]).cumsum()
    return cum_tp_vol / cum_vol


def obv(df: pd.DataFrame) -> pd.Series:
    """On-Balance Volume."""
    direction = np.sign(df["Close"].diff())
    direction.iloc[0] = 0
    return (direction * df["Volume"]).cumsum()


def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add all common technical indicators to a DataFrame.

    This is the convenience function — call it and get everything.
    """
    out = df.copy()
    close = out["Close"]

    # Moving averages
    out["SMA5"] = sma(close, 5)
    out["SMA10"] = sma(close, 10)
    out["SMA20"] = sma(close, 20)
    out["SMA60"] = sma(close, 60)
    out["EMA12"] = ema(close, 12)
    out["EMA26"] = ema(close, 26)

    # RSI
    out["RSI"] = rsi(close, 14)

    # MACD
    out["MACD"], out["MACD_Signal"], out["MACD_Hist"] = macd(close)

    # Bollinger Bands
    out["BB_Upper"], out["BB_Middle"], out["BB_Lower"] = bollinger_bands(close)

    # ATR
    out["ATR"] = atr(out, 14)

    # Stochastic
    out["Stoch_K"], out["Stoch_D"] = stochastic(out)

    # OBV
    out["OBV"] = obv(out)

    return out
