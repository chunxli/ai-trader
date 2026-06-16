"""Custom Textual widgets for AI Trader."""

from __future__ import annotations

from io import StringIO

import plotext as plt
from textual.widgets import DataTable, RichLog, Static

from ai_trader.data import StockData
from ai_trader.strategy import AIAnalysis
from ai_trader.trading import Portfolio, get_stats


# ── Chart ──────────────────────────────────────────────────────────────
class ChartWidget(Static):
    """Terminal price chart using plotext."""

    DEFAULT_CSS = """
    ChartWidget {
        height: 1fr;
        min-height: 12;
        padding: 0;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._data: StockData | None = None

    def update_data(self, data: StockData) -> None:
        self._data = data
        self._render_chart()

    def _render_chart(self) -> None:
        if not self._data:
            self.update("📈 等待数据...")
            return

        df = self._data.df.tail(60)
        dates = [d.strftime("%m/%d") for d in df.index]
        closes = df["Close"].tolist()

        plt.clear_figure()
        plt.theme("dark")
        plt.plot_size(self.size.width - 2, max(self.size.height - 2, 8))
        plt.title(f"{self._data.name} ({self._data.symbol})")
        plt.xlabel("Date")
        plt.ylabel(f"Price ({self._data.currency})")

        plt.plot(closes, label="Close", marker="braille")

        # Add SMA lines
        if len(closes) >= 20:
            import numpy as np
            sma20 = [
                float(np.mean(closes[max(0, i-19):i+1]))
                for i in range(len(closes))
            ]
            plt.plot(sma20, label="SMA20", marker="braille")

        if len(closes) >= 5:
            import numpy as np
            sma5 = [
                float(np.mean(closes[max(0, i-4):i+1]))
                for i in range(len(closes))
            ]
            plt.plot(sma5, label="SMA5", marker="braille")

        buf = StringIO()
        plt.savefig(buf)
        self.update(buf.getvalue())

    def on_resize(self) -> None:
        self._render_chart()


# ── Watchlist ──────────────────────────────────────────────────────────
class WatchlistTable(Static):
    """Watchlist with live prices."""

    DEFAULT_CSS = """
    WatchlistTable {
        height: auto;
        max-height: 14;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._table: DataTable | None = None
        self._symbols: dict[str, StockData] = {}

    def compose(self):
        table = DataTable(id="watchlist-table", cursor_type="row")
        table.add_columns("代码", "名称", "价格", "涨跌%", "成交量")
        self._table = table
        yield table

    def update_symbol(self, data: StockData) -> None:
        self._symbols[data.symbol] = data
        self._refresh_table()

    def _refresh_table(self) -> None:
        if not self._table:
            return
        self._table.clear()
        for sym, data in self._symbols.items():
            df = data.df
            if df.empty:
                continue
            latest = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else latest
            change_pct = (latest["Close"] - prev["Close"]) / prev["Close"] * 100
            color = "green" if change_pct >= 0 else "red"

            self._table.add_row(
                data.symbol,
                data.name[:12],
                f"{latest['Close']:.2f}",
                f"[{color}]{change_pct:+.2f}%[/]",
                f"{latest['Volume']:,.0f}",
                key=data.symbol,
            )


# ── Portfolio Summary ──────────────────────────────────────────────────
class PortfolioSummary(Static):
    """Portfolio overview panel."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)

    def update_portfolio(self, portfolio: Portfolio) -> None:
        pnl = portfolio.total_pnl
        ret = portfolio.total_return
        color = "green" if pnl >= 0 else "red"

        text = (
            f"[bold]💰 账户概览[/]\n"
            f"总资产: [bold]{portfolio.total_value:>12,.2f}[/]\n"
            f"可用资金: {portfolio.cash:>12,.2f}\n"
            f"持仓市值: {sum(p.market_value for p in portfolio.positions.values()):>12,.2f}\n"
            f"总收益: [{color}]{pnl:>+12,.2f} ({ret:+.2f}%)[/]"
        )
        self.update(text)


# ── Positions ──────────────────────────────────────────────────────────
class PositionsTable(Static):
    """Current positions table."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._table: DataTable | None = None

    def compose(self):
        table = DataTable(id="positions-table", cursor_type="row")
        table.add_columns("代码", "数量", "成本价", "现价", "盈亏", "盈亏%")
        self._table = table
        yield table

    def update_positions(self, portfolio: Portfolio) -> None:
        if not self._table:
            return
        self._table.clear()
        for sym, pos in portfolio.positions.items():
            color = "green" if pos.unrealized_pnl >= 0 else "red"
            self._table.add_row(
                pos.symbol,
                str(pos.quantity),
                f"{pos.avg_cost:.2f}",
                f"{pos.current_price:.2f}",
                f"[{color}]{pos.unrealized_pnl:+,.2f}[/]",
                f"[{color}]{pos.unrealized_pnl_pct:+.2f}%[/]",
                key=sym,
            )


# ── AI Panel ───────────────────────────────────────────────────────────
class AIPanel(Static):
    """AI analysis results panel."""

    DEFAULT_CSS = """
    AIPanel {
        height: 1fr;
        min-height: 10;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__("🤖 [bold]AI 分析[/]\n[dim]按 a 开始分析选中股票[/]", **kwargs)

    def show_analysis(self, symbol: str, analysis: AIAnalysis) -> None:
        factors = "\n".join(f"  • {f}" for f in analysis.key_factors[:5])
        risk_color = {"low": "green", "medium": "yellow", "high": "red"}.get(
            analysis.risk_level, "yellow"
        )

        text = (
            f"🤖 [bold]AI 分析 — {symbol}[/]\n"
            f"\n"
            f"信号: {analysis.signal.emoji} [bold]{analysis.signal.label}[/]\n"
            f"置信度: {'█' * int(analysis.confidence * 10)}{'░' * (10 - int(analysis.confidence * 10))} {analysis.confidence:.0%}\n"
            f"风险: [{risk_color}]{analysis.risk_level.upper()}[/]\n"
        )
        if analysis.price_target:
            text += f"目标价: {analysis.price_target:.2f}\n"
        if analysis.stop_loss:
            text += f"止损价: {analysis.stop_loss:.2f}\n"
        text += f"\n关键因素:\n{factors}\n\n{analysis.reasoning}"

        self.update(text)


# ── Order Panel ────────────────────────────────────────────────────────
class OrderPanel(Static):
    """Quick order panel."""

    def __init__(self, **kwargs) -> None:
        super().__init__(
            "[bold]📋 快捷操作[/]\n"
            "[b] 买入选中  [s] 卖出选中\n"
            "[a] AI分析    [r] 刷新行情\n"
            "[1] 自选股 [2] 持仓 [3] 交易记录",
            **kwargs,
        )


# ── Stats Panel ────────────────────────────────────────────────────────
class StatsPanel(Static):
    """Trading statistics panel."""

    def __init__(self, **kwargs) -> None:
        super().__init__("[bold]📊 交易统计[/]\n[dim]暂无交易记录[/]", **kwargs)

    def update_stats(self, portfolio: Portfolio) -> None:
        s = get_stats(portfolio)
        if s["total_trades"] == 0:
            self.update("[bold]📊 交易统计[/]\n[dim]暂无交易记录[/]")
            return

        wr_color = "green" if s["win_rate"] >= 50 else "red"
        pnl_color = "green" if s["total_pnl"] >= 0 else "red"

        self.update(
            f"[bold]📊 交易统计[/]\n"
            f"总交易: {s['total_trades']}  "
            f"胜率: [{wr_color}]{s['win_rate']:.1f}%[/]\n"
            f"总收益: [{pnl_color}]{s['total_pnl']:+,.2f} ({s['total_return_pct']:+.2f}%)[/]\n"
            f"最佳: [green]{s['best_trade']:+,.2f}[/]  "
            f"最差: [red]{s['worst_trade']:+,.2f}[/]"
        )


# ── Trades Log ─────────────────────────────────────────────────────────
class TradesLog(Static):
    """Trade history display."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._table: DataTable | None = None

    def compose(self):
        table = DataTable(id="trades-table")
        table.add_columns("时间", "方向", "代码", "数量", "价格", "金额")
        self._table = table
        yield table

    def update_trades(self, portfolio: Portfolio) -> None:
        if not self._table:
            return
        self._table.clear()
        for trade in reversed(portfolio.trades[-50:]):
            color = "green" if trade.side == "BUY" else "red"
            ts = trade.timestamp[:16] if len(trade.timestamp) > 16 else trade.timestamp
            self._table.add_row(
                ts,
                f"[{color}]{trade.side}[/]",
                trade.symbol,
                str(trade.quantity),
                f"{trade.price:.2f}",
                f"{trade.total:,.2f}",
            )
