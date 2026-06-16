"""Modal dialogs for the TUI."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static


class TradeDialog(ModalScreen[dict | None]):
    """Buy/sell dialog with quantity input."""

    DEFAULT_CSS = """
    TradeDialog {
        align: center middle;
    }

    #trade-dialog-box {
        width: 50;
        height: auto;
        max-height: 20;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }

    #trade-dialog-box Label {
        margin: 1 0 0 0;
    }

    #trade-dialog-box Input {
        margin: 0 0 1 0;
    }

    #trade-dialog-buttons {
        height: auto;
        margin: 1 0 0 0;
        align-horizontal: right;
    }

    #trade-dialog-buttons Button {
        margin: 0 1;
    }

    .trade-info {
        color: $text-muted;
    }
    """

    BINDINGS = [("escape", "cancel", "取消")]

    def __init__(
        self,
        symbol: str,
        side: str,  # "BUY" or "SELL"
        price: float,
        max_qty: int,
        cash: float,
    ) -> None:
        super().__init__()
        self.symbol = symbol
        self.side = side
        self.price = price
        self.max_qty = max_qty
        self.cash = cash

    def compose(self) -> ComposeResult:
        side_label = "买入" if self.side == "BUY" else "卖出"
        side_color = "green" if self.side == "BUY" else "red"

        with Vertical(id="trade-dialog-box"):
            yield Label(f"[bold {side_color}]{side_label} {self.symbol}[/]")
            yield Static(f"当前价格: {self.price:.2f}", classes="trade-info")
            yield Static(
                f"可用资金: {self.cash:,.2f}" if self.side == "BUY"
                else f"持有数量: {self.max_qty}",
                classes="trade-info",
            )
            yield Static(f"最大可{side_label}: {self.max_qty} 股", classes="trade-info")
            yield Label("数量:")
            yield Input(
                value=str(self.max_qty),
                placeholder="输入股数",
                id="qty-input",
                type="integer",
            )
            with Horizontal(id="trade-dialog-buttons"):
                yield Button("取消", variant="default", id="btn-cancel")
                yield Button(
                    f"确认{side_label}",
                    variant="success" if self.side == "BUY" else "error",
                    id="btn-confirm",
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-confirm":
            qty_input = self.query_one("#qty-input", Input)
            try:
                qty = int(qty_input.value)
                if 0 < qty <= self.max_qty:
                    self.dismiss({"side": self.side, "symbol": self.symbol, "quantity": qty})
                else:
                    qty_input.value = str(self.max_qty)
            except ValueError:
                qty_input.value = str(self.max_qty)
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class SearchDialog(ModalScreen[str | None]):
    """Search and add a symbol to watchlist."""

    DEFAULT_CSS = """
    SearchDialog {
        align: center middle;
    }

    #search-dialog-box {
        width: 50;
        height: auto;
        max-height: 18;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }

    #search-dialog-box Input {
        margin: 1 0;
    }

    #search-buttons {
        height: auto;
        margin: 1 0 0 0;
        align-horizontal: right;
    }

    #search-buttons Button {
        margin: 0 1;
    }
    """

    BINDINGS = [("escape", "cancel", "取消")]

    def compose(self) -> ComposeResult:
        with Vertical(id="search-dialog-box"):
            yield Label("[bold]🔍 添加股票[/]")
            yield Static("输入代码 (如 AAPL, TSLA, 510300.SS)", classes="trade-info")
            yield Input(placeholder="股票代码", id="symbol-input")
            with Horizontal(id="search-buttons"):
                yield Button("取消", variant="default", id="btn-cancel")
                yield Button("添加", variant="primary", id="btn-add")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-add":
            inp = self.query_one("#symbol-input", Input)
            symbol = inp.value.strip().upper()
            if symbol:
                self.dismiss(symbol)
            else:
                inp.focus()
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        symbol = event.value.strip().upper()
        if symbol:
            self.dismiss(symbol)

    def action_cancel(self) -> None:
        self.dismiss(None)


class BacktestDialog(ModalScreen[dict | None]):
    """Configure and run a backtest."""

    DEFAULT_CSS = """
    BacktestDialog {
        align: center middle;
    }

    #backtest-dialog-box {
        width: 60;
        height: auto;
        max-height: 22;
        border: thick $warning;
        background: $surface;
        padding: 1 2;
    }

    #backtest-dialog-box Label {
        margin: 1 0 0 0;
    }

    #backtest-buttons {
        height: auto;
        margin: 1 0 0 0;
        align-horizontal: right;
    }

    #backtest-buttons Button {
        margin: 0 1;
    }
    """

    BINDINGS = [("escape", "cancel", "取消")]

    def __init__(self, symbol: str) -> None:
        super().__init__()
        self.symbol = symbol

    def compose(self) -> ComposeResult:
        strategies = [
            ("sma_cross", "SMA 均线交叉"),
            ("rsi", "RSI 超买超卖"),
            ("macd", "MACD 交叉"),
            ("bollinger", "布林带反转"),
        ]

        with Vertical(id="backtest-dialog-box"):
            yield Label(f"[bold]📈 回测 {self.symbol}[/]")
            yield Label("策略:")
            yield Select(
                [(name, key) for key, name in strategies],
                id="strategy-select",
                value="sma_cross",
            )
            yield Label("周期:")
            yield Select(
                [
                    ("3个月", "3mo"),
                    ("6个月", "6mo"),
                    ("1年", "1y"),
                    ("2年", "2y"),
                    ("5年", "5y"),
                ],
                id="period-select",
                value="1y",
            )
            with Horizontal(id="backtest-buttons"):
                yield Button("取消", variant="default", id="btn-cancel")
                yield Button("开始回测", variant="warning", id="btn-run")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-run":
            strategy = self.query_one("#strategy-select", Select).value
            period = self.query_one("#period-select", Select).value
            self.dismiss({
                "symbol": self.symbol,
                "strategy": strategy,
                "period": period,
            })
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)
