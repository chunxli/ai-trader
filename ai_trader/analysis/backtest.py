"""Backtesting engine for strategy evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from ai_trader.analysis.indicators import add_all_indicators
from ai_trader.trading import Portfolio, TradingConfig, Trade


@dataclass
class BacktestResult:
    """Results of a backtest run."""

    symbol: str
    strategy_name: str
    start_date: str
    end_date: str
    initial_capital: float
    final_value: float
    total_return: float  # percentage
    total_trades: int
    win_rate: float  # percentage
    max_drawdown: float  # percentage
    sharpe_ratio: float
    trades: list[Trade] = field(default_factory=list)
    equity_curve: list[float] = field(default_factory=list)

    @property
    def total_pnl(self) -> float:
        return self.final_value - self.initial_capital


# ── Built-in Strategies ────────────────────────────────────────────────

def strategy_sma_cross(
    df: pd.DataFrame,
    fast: int = 5,
    slow: int = 20,
) -> pd.Series:
    """SMA crossover strategy.

    Returns a Series of signals: 1 = buy, -1 = sell, 0 = hold.
    """
    sma_fast = df["Close"].rolling(window=fast, min_periods=1).mean()
    sma_slow = df["Close"].rolling(window=slow, min_periods=1).mean()

    signals = pd.Series(0, index=df.index)

    # Buy when fast crosses above slow
    signals[(sma_fast > sma_slow) & (sma_fast.shift(1) <= sma_slow.shift(1))] = 1
    # Sell when fast crosses below slow
    signals[(sma_fast < sma_slow) & (sma_fast.shift(1) >= sma_slow.shift(1))] = -1

    return signals


def strategy_rsi(
    df: pd.DataFrame,
    period: int = 14,
    oversold: float = 30.0,
    overbought: float = 70.0,
) -> pd.Series:
    """RSI mean-reversion strategy."""
    from ai_trader.analysis.indicators import rsi as calc_rsi

    rsi_values = calc_rsi(df["Close"], period)
    signals = pd.Series(0, index=df.index)

    signals[rsi_values < oversold] = 1  # Oversold → buy
    signals[rsi_values > overbought] = -1  # Overbought → sell

    return signals


def strategy_macd(df: pd.DataFrame) -> pd.Series:
    """MACD crossover strategy."""
    from ai_trader.analysis.indicators import macd as calc_macd

    macd_line, signal_line, hist = calc_macd(df["Close"])
    signals = pd.Series(0, index=df.index)

    # Buy when MACD crosses above signal
    signals[(macd_line > signal_line) & (macd_line.shift(1) <= signal_line.shift(1))] = 1
    # Sell when MACD crosses below signal
    signals[(macd_line < signal_line) & (macd_line.shift(1) >= signal_line.shift(1))] = -1

    return signals


def strategy_bollinger(df: pd.DataFrame) -> pd.Series:
    """Bollinger Bands mean-reversion strategy."""
    from ai_trader.analysis.indicators import bollinger_bands

    upper, middle, lower = bollinger_bands(df["Close"])
    signals = pd.Series(0, index=df.index)

    signals[df["Close"] < lower] = 1  # Price below lower band → buy
    signals[df["Close"] > upper] = -1  # Price above upper band → sell

    return signals


STRATEGIES = {
    "sma_cross": ("SMA 均线交叉", strategy_sma_cross),
    "rsi": ("RSI 超买超卖", strategy_rsi),
    "macd": ("MACD 交叉", strategy_macd),
    "bollinger": ("布林带反转", strategy_bollinger),
}


# ── Backtest Engine ────────────────────────────────────────────────────

def run_backtest(
    symbol: str,
    df: pd.DataFrame,
    strategy_name: str = "sma_cross",
    initial_capital: float = 100_000.0,
    config: TradingConfig | None = None,
) -> BacktestResult:
    """Run a backtest with a given strategy.

    Args:
        symbol: Stock symbol
        df: OHLCV DataFrame
        strategy_name: One of STRATEGIES keys
        initial_capital: Starting capital
        config: Trading config (commission, slippage etc.)

    Returns:
        BacktestResult with full equity curve and stats
    """
    cfg = config or TradingConfig()
    portfolio = Portfolio(cash=initial_capital, initial_capital=initial_capital, config=cfg)

    if strategy_name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy_name}. Choose from: {list(STRATEGIES.keys())}")

    _, strategy_fn = STRATEGIES[strategy_name]
    signals = strategy_fn(df)

    equity_curve = []
    holding = False

    for i in range(len(df)):
        row = df.iloc[i]
        price = float(row["Close"])
        signal = int(signals.iloc[i])

        # Update current prices
        if symbol in portfolio.positions:
            portfolio.positions[symbol].current_price = price

        if signal == 1 and not holding:
            # Buy
            shares = portfolio.max_shares(price)
            if shares > 0:
                portfolio.buy(symbol, price, shares)
                holding = True

        elif signal == -1 and holding:
            # Sell all
            portfolio.sell(symbol, price)
            holding = False

        equity_curve.append(portfolio.total_value)

    # Close any open position at end
    if holding and symbol in portfolio.positions:
        final_price = float(df.iloc[-1]["Close"])
        portfolio.sell(symbol, final_price)

    # Calculate stats
    equity = pd.Series(equity_curve)
    peak = equity.cummax()
    drawdown = (equity - peak) / peak
    max_drawdown = float(drawdown.min()) * 100

    # Sharpe ratio (annualized, daily data)
    returns = equity.pct_change().dropna()
    if len(returns) > 1 and returns.std() > 0:
        sharpe = float(returns.mean() / returns.std() * (252 ** 0.5))
    else:
        sharpe = 0.0

    # Win rate
    buy_trades = [t for t in portfolio.trades if t.side == "BUY"]
    sell_trades = [t for t in portfolio.trades if t.side == "SELL"]
    wins = 0
    for sell in sell_trades:
        matching = [b for b in buy_trades if b.symbol == sell.symbol]
        if matching and sell.price > matching[0].price:
            wins += 1
    total_closed = len(sell_trades)
    win_rate = (wins / total_closed * 100) if total_closed > 0 else 0.0

    return BacktestResult(
        symbol=symbol,
        strategy_name=strategy_name,
        start_date=str(df.index[0].date()) if hasattr(df.index[0], 'date') else str(df.index[0]),
        end_date=str(df.index[-1].date()) if hasattr(df.index[-1], 'date') else str(df.index[-1]),
        initial_capital=initial_capital,
        final_value=portfolio.total_value,
        total_return=portfolio.total_return,
        total_trades=len(portfolio.trades),
        win_rate=win_rate,
        max_drawdown=max_drawdown,
        sharpe_ratio=sharpe,
        trades=portfolio.trades,
        equity_curve=equity_curve,
    )
