"""Textual TUI application for AI Trader."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Vertical
from textual.widgets import (
    DataTable,
    Footer,
    Header,
    RichLog,
    Static,
    TabbedContent,
    TabPane,
)

from ai_trader.config import AppConfig
from ai_trader.trading import Portfolio
from ai_trader.ui.widgets import (
    AIPanel,
    ChartWidget,
    OrderPanel,
    PortfolioSummary,
    PositionsTable,
    StatsPanel,
    TradesLog,
    WatchlistTable,
)


class AITraderApp(App):
    """AI-powered stock trading simulator."""

    TITLE = "🤖 AI Trader"
    SUB_TITLE = "模拟交易终端"

    CSS = """
    Screen {
        layout: grid;
        grid-size: 2 2;
        grid-columns: 2fr 1fr;
        grid-rows: 3fr 2fr;
        padding: 0;
    }

    #main-panel {
        row-span: 1;
        border: solid $primary;
        padding: 0 1;
    }

    #right-panel {
        row-span: 2;
        border: solid $secondary;
        padding: 0 1;
    }

    #bottom-panel {
        border: solid $primary;
        padding: 0 1;
    }

    WatchlistTable {
        height: auto;
        max-height: 12;
    }

    ChartWidget {
        height: 1fr;
        min-height: 10;
    }

    PortfolioSummary {
        height: auto;
        max-height: 5;
        padding: 0 1;
        border: solid $accent;
    }

    AIPanel {
        height: 1fr;
        border: solid $warning;
        padding: 0 1;
    }

    OrderPanel {
        height: auto;
        max-height: 8;
        border: solid $success;
        padding: 0 1;
    }

    StatsPanel {
        height: auto;
        padding: 0 1;
    }

    PositionsTable {
        height: 1fr;
    }

    TradesLog {
        height: 1fr;
    }

    .section-title {
        text-style: bold;
        color: $text;
        padding: 0 1;
        background: $surface;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "退出", show=True),
        Binding("r", "refresh", "刷新", show=True),
        Binding("a", "analyze", "AI分析", show=True),
        Binding("b", "buy", "买入", show=True),
        Binding("s", "sell", "卖出", show=True),
        Binding("t", "backtest", "回测", show=True),
        Binding("f", "search", "搜索", show=True),
        Binding("1", "tab_market", "行情"),
        Binding("2", "tab_positions", "持仓"),
        Binding("3", "tab_trades", "记录"),
    ]

    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.config = config or AppConfig.load()
        self.portfolio = Portfolio.load(self.config.trading)
        self.selected_symbol: str = self.config.watchlist[0] if self.config.watchlist else "AAPL"

    def compose(self) -> ComposeResult:
        yield Header()

        # ── Left: Chart + Tabs ─────────────────────────────────────────
        with Container(id="main-panel"):
            yield ChartWidget(id="chart")
            with TabbedContent():
                with TabPane("📊 自选股", id="tab-watchlist"):
                    yield WatchlistTable(id="watchlist")
                with TabPane("💼 持仓", id="tab-positions"):
                    yield PositionsTable(id="positions")
                with TabPane("📜 交易记录", id="tab-trades"):
                    yield TradesLog(id="trades-log")

        # ── Right: Portfolio + AI + Order ───────────────────────────────
        with Vertical(id="right-panel"):
            yield PortfolioSummary(id="portfolio-summary")
            yield AIPanel(id="ai-panel")
            yield OrderPanel(id="order-panel")
            yield StatsPanel(id="stats-panel")

        # ── Bottom: Activity log ───────────────────────────────────────
        with Container(id="bottom-panel"):
            yield RichLog(id="activity-log", highlight=True, markup=True, max_lines=200)

        yield Footer()

    async def on_mount(self) -> None:
        """Load data on startup."""
        log = self.query_one("#activity-log", RichLog)
        log.write("[bold green]AI Trader 启动[/] 🤖")
        log.write(f"初始资金: {self.config.trading.initial_capital:,.2f}")
        log.write(f"AI 提供商: {self.config.ai.provider}")
        log.write(f"自选股: {', '.join(self.config.watchlist)}")
        log.write(
            "快捷键: [bold]r[/]刷新 [bold]a[/]AI分析 "
            "[bold]b[/]买入 [bold]s[/]卖出 [bold]t[/]回测 [bold]f[/]搜索"
        )
        self.run_worker(self._refresh_data(), name="init-refresh")

    # ── Data refresh ───────────────────────────────────────────────────
    async def _refresh_data(self) -> None:
        """Fetch latest market data."""
        log = self.query_one("#activity-log", RichLog)
        log.write("[dim]正在获取行情数据...[/]")

        try:
            from ai_trader.data import fetch_stock

            watchlist = self.query_one("#watchlist", WatchlistTable)
            chart = self.query_one("#chart", ChartWidget)

            for symbol in self.config.watchlist:
                try:
                    data = fetch_stock(
                        symbol,
                        period=self.config.default_period,
                        interval=self.config.default_interval,
                    )
                    watchlist.update_symbol(data)

                    if symbol == self.selected_symbol:
                        chart.update_data(data)

                    self.portfolio.update_prices({data.symbol: data.latest_price})
                except Exception as e:
                    log.write(f"[red]获取 {symbol} 失败: {e}[/]")

            self._refresh_portfolio_widgets()
            log.write("[bold green]行情已刷新 ✓[/]")
        except Exception as e:
            log.write(f"[bold red]刷新失败: {e}[/]")

    def _refresh_portfolio_widgets(self) -> None:
        """Refresh all portfolio-related widgets."""
        summary = self.query_one("#portfolio-summary", PortfolioSummary)
        summary.update_portfolio(self.portfolio)
        positions = self.query_one("#positions", PositionsTable)
        positions.update_positions(self.portfolio)
        stats = self.query_one("#stats-panel", StatsPanel)
        stats.update_stats(self.portfolio)
        trades_log = self.query_one("#trades-log", TradesLog)
        trades_log.update_trades(self.portfolio)

    # ── Actions ────────────────────────────────────────────────────────
    async def action_refresh(self) -> None:
        self.run_worker(self._refresh_data(), name="refresh")

    async def action_analyze(self) -> None:
        """Run AI analysis on selected symbol."""
        log = self.query_one("#activity-log", RichLog)
        ai_panel = self.query_one("#ai-panel", AIPanel)
        log.write(f"[dim]正在分析 {self.selected_symbol}...[/]")

        try:
            from ai_trader.data import fetch_stock
            from ai_trader.strategy import analyze

            data = fetch_stock(self.selected_symbol, period=self.config.default_period)
            result = analyze(self.selected_symbol, data.df, self.config.ai)

            ai_panel.show_analysis(self.selected_symbol, result)
            log.write(
                f"[bold]{self.selected_symbol}[/] AI 信号: "
                f"{result.signal.emoji} {result.signal.label} "
                f"(置信度 {result.confidence:.0%})"
            )
        except Exception as e:
            log.write(f"[bold red]AI 分析失败: {e}[/]")

    async def action_buy(self) -> None:
        """Open buy dialog."""
        log = self.query_one("#activity-log", RichLog)
        try:
            from ai_trader.data import fetch_quote

            quote = fetch_quote(self.selected_symbol)
            max_shares = self.portfolio.max_shares(quote.price)

            if max_shares <= 0:
                log.write(f"[yellow]资金不足，无法买入 {self.selected_symbol}[/]")
                return

            from ai_trader.ui.dialogs import TradeDialog

            result = await self.push_screen_wait(
                TradeDialog(
                    symbol=self.selected_symbol,
                    side="BUY",
                    price=quote.price,
                    max_qty=max_shares,
                    cash=self.portfolio.cash,
                )
            )

            if result:
                trade = self.portfolio.buy(result["symbol"], quote.price, result["quantity"])
                if trade:
                    self.portfolio.save()
                    log.write(
                        f"[bold green]买入[/] {trade.symbol} × {trade.quantity} "
                        f"@ {trade.price:.2f} = {trade.total:,.2f}"
                    )
                    self._refresh_portfolio_widgets()
        except Exception as e:
            log.write(f"[bold red]买入失败: {e}[/]")

    async def action_sell(self) -> None:
        """Open sell dialog."""
        log = self.query_one("#activity-log", RichLog)
        try:
            if self.selected_symbol not in self.portfolio.positions:
                log.write(f"[yellow]没有 {self.selected_symbol} 的持仓[/]")
                return

            from ai_trader.data import fetch_quote
            from ai_trader.ui.dialogs import TradeDialog

            quote = fetch_quote(self.selected_symbol)
            pos = self.portfolio.positions[self.selected_symbol]

            result = await self.push_screen_wait(
                TradeDialog(
                    symbol=self.selected_symbol,
                    side="SELL",
                    price=quote.price,
                    max_qty=pos.quantity,
                    cash=self.portfolio.cash,
                )
            )

            if result:
                trade = self.portfolio.sell(result["symbol"], quote.price, result["quantity"])
                if trade:
                    self.portfolio.save()
                    log.write(
                        f"[bold red]卖出[/] {trade.symbol} × {trade.quantity} "
                        f"@ {trade.price:.2f} = {trade.total:,.2f}"
                    )
                    self._refresh_portfolio_widgets()
        except Exception as e:
            log.write(f"[bold red]卖出失败: {e}[/]")

    async def action_backtest(self) -> None:
        """Open backtest dialog and run backtest."""
        from ai_trader.ui.dialogs import BacktestDialog

        result = await self.push_screen_wait(BacktestDialog(self.selected_symbol))
        if not result:
            return

        log = self.query_one("#activity-log", RichLog)
        log.write(f"[dim]正在回测 {result['symbol']} ({result['strategy']}, {result['period']})...[/]")

        try:
            from ai_trader.analysis.backtest import STRATEGIES, run_backtest
            from ai_trader.data import fetch_stock

            data = fetch_stock(result["symbol"], period=result["period"])
            bt = run_backtest(
                symbol=data.symbol,
                df=data.df,
                strategy_name=result["strategy"],
                initial_capital=self.config.trading.initial_capital,
                config=self.config.trading,
            )

            strategy_label = STRATEGIES[result["strategy"]][0]
            ret_color = "green" if bt.total_return >= 0 else "red"
            dd_color = "red" if bt.max_drawdown < -10 else "yellow"

            log.write(f"\n[bold]═══ 回测结果: {bt.symbol} ({strategy_label}) ═══[/]")
            log.write(f"  期间: {bt.start_date} → {bt.end_date}")
            log.write(f"  初始资金: {bt.initial_capital:,.2f}")
            log.write(f"  最终净值: [{ret_color}]{bt.final_value:,.2f}[/]")
            log.write(f"  总收益: [{ret_color}]{bt.total_return:+.2f}%[/]")
            log.write(f"  最大回撤: [{dd_color}]{bt.max_drawdown:.2f}%[/]")
            log.write(f"  夏普比率: {bt.sharpe_ratio:.2f}")
            log.write(f"  总交易: {bt.total_trades} 笔, 胜率: {bt.win_rate:.1f}%")
            log.write("")

            # Update chart with equity curve
            ai_panel = self.query_one("#ai-panel", AIPanel)
            ai_panel.update(
                f"[bold]📈 回测 — {bt.symbol} ({strategy_label})[/]\n\n"
                f"收益: [{ret_color}]{bt.total_return:+.2f}%[/]  "
                f"回撤: [{dd_color}]{bt.max_drawdown:.2f}%[/]\n"
                f"夏普: {bt.sharpe_ratio:.2f}  "
                f"胜率: {bt.win_rate:.1f}%\n"
                f"交易: {bt.total_trades} 笔"
            )

        except Exception as e:
            log.write(f"[bold red]回测失败: {e}[/]")

    async def action_search(self) -> None:
        """Open search dialog to add a symbol."""
        from ai_trader.ui.dialogs import SearchDialog

        result = await self.push_screen_wait(SearchDialog())
        if not result:
            return

        log = self.query_one("#activity-log", RichLog)
        symbol = result.upper()

        if symbol in self.config.watchlist:
            log.write(f"[yellow]{symbol} 已在自选股中[/]")
            self.selected_symbol = symbol
            return

        log.write(f"[dim]正在添加 {symbol}...[/]")
        try:
            from ai_trader.data import fetch_stock

            data = fetch_stock(symbol, period=self.config.default_period)
            self.config.watchlist.append(data.symbol)
            self.config.save()

            watchlist = self.query_one("#watchlist", WatchlistTable)
            watchlist.update_symbol(data)

            self.selected_symbol = data.symbol
            chart = self.query_one("#chart", ChartWidget)
            chart.update_data(data)

            log.write(f"[bold green]已添加 {data.name} ({data.symbol}) ✓[/]")
        except Exception as e:
            log.write(f"[bold red]添加失败: {e}[/]")

    # ── Event handlers ─────────────────────────────────────────────────
    async def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle watchlist row selection."""
        if event.data_table.id == "watchlist-table":
            row_data = event.data_table.get_row(event.row_key)
            if row_data:
                self.selected_symbol = str(row_data[0])
                log = self.query_one("#activity-log", RichLog)
                log.write(f"选中: [bold]{self.selected_symbol}[/]")

                try:
                    from ai_trader.data import fetch_stock

                    data = fetch_stock(self.selected_symbol, period=self.config.default_period)
                    chart = self.query_one("#chart", ChartWidget)
                    chart.update_data(data)
                except Exception:
                    pass

    def action_tab_market(self) -> None:
        self.query_one(TabbedContent).active = "tab-watchlist"

    def action_tab_positions(self) -> None:
        self.query_one(TabbedContent).active = "tab-positions"

    def action_tab_trades(self) -> None:
        self.query_one(TabbedContent).active = "tab-trades"
