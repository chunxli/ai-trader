"""Portfolio management and simulated trading engine."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

from ai_trader.config import DATA_DIR, TradingConfig


class OrderSide(Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Trade:
    """A completed trade record."""
    timestamp: str
    symbol: str
    side: str
    quantity: int
    price: float
    commission: float
    total: float  # net cost/proceeds

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "symbol": self.symbol,
            "side": self.side,
            "quantity": self.quantity,
            "price": self.price,
            "commission": self.commission,
            "total": self.total,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Trade":
        return cls(**d)


@dataclass
class Position:
    """Current position in a symbol."""
    symbol: str
    quantity: int
    avg_cost: float
    current_price: float = 0.0

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.quantity * self.avg_cost

    @property
    def unrealized_pnl(self) -> float:
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.cost_basis == 0:
            return 0.0
        return self.unrealized_pnl / self.cost_basis * 100

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "quantity": self.quantity,
            "avg_cost": self.avg_cost,
            "current_price": self.current_price,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Position":
        return cls(**d)


@dataclass
class Portfolio:
    """Simulated trading portfolio."""
    cash: float
    initial_capital: float
    positions: dict[str, Position] = field(default_factory=dict)
    trades: list[Trade] = field(default_factory=list)
    config: TradingConfig = field(default_factory=TradingConfig)

    @property
    def total_value(self) -> float:
        """Total portfolio value = cash + positions."""
        pos_value = sum(p.market_value for p in self.positions.values())
        return self.cash + pos_value

    @property
    def total_return(self) -> float:
        """Total return percentage."""
        return (self.total_value - self.initial_capital) / self.initial_capital * 100

    @property
    def total_pnl(self) -> float:
        """Total P&L in currency."""
        return self.total_value - self.initial_capital

    def can_buy(self, price: float, quantity: int) -> bool:
        """Check if we have enough cash to buy."""
        cost = price * quantity * (1 + self.config.commission_rate + self.config.slippage)
        return cost <= self.cash

    def max_shares(self, price: float) -> int:
        """Max shares we can buy at this price."""
        max_capital = self.total_value * self.config.max_position_pct
        available = min(self.cash, max_capital)
        effective_price = price * (1 + self.config.commission_rate + self.config.slippage)
        return int(available / effective_price)

    def buy(self, symbol: str, price: float, quantity: int) -> Trade | None:
        """Execute a buy order."""
        if quantity <= 0 or not self.can_buy(price, quantity):
            return None

        fill_price = price * (1 + self.config.slippage)
        commission = fill_price * quantity * self.config.commission_rate
        total_cost = fill_price * quantity + commission

        # Update cash
        self.cash -= total_cost

        # Update position
        if symbol in self.positions:
            pos = self.positions[symbol]
            total_qty = pos.quantity + quantity
            pos.avg_cost = (pos.cost_basis + fill_price * quantity) / total_qty
            pos.quantity = total_qty
        else:
            self.positions[symbol] = Position(
                symbol=symbol,
                quantity=quantity,
                avg_cost=fill_price,
                current_price=price,
            )

        trade = Trade(
            timestamp=datetime.now().isoformat(),
            symbol=symbol,
            side="BUY",
            quantity=quantity,
            price=fill_price,
            commission=commission,
            total=total_cost,
        )
        self.trades.append(trade)
        return trade

    def sell(self, symbol: str, price: float, quantity: int | None = None) -> Trade | None:
        """Execute a sell order. If quantity is None, sell all."""
        if symbol not in self.positions:
            return None

        pos = self.positions[symbol]
        qty = quantity or pos.quantity
        qty = min(qty, pos.quantity)
        if qty <= 0:
            return None

        fill_price = price * (1 - self.config.slippage)
        commission = fill_price * qty * self.config.commission_rate
        proceeds = fill_price * qty - commission

        # Update cash
        self.cash += proceeds

        # Update position
        pos.quantity -= qty
        if pos.quantity <= 0:
            del self.positions[symbol]

        trade = Trade(
            timestamp=datetime.now().isoformat(),
            symbol=symbol,
            side="SELL",
            quantity=qty,
            price=fill_price,
            commission=commission,
            total=proceeds,
        )
        self.trades.append(trade)
        return trade

    def update_prices(self, prices: dict[str, float]) -> None:
        """Update current prices for all positions."""
        for symbol, price in prices.items():
            if symbol in self.positions:
                self.positions[symbol].current_price = price

    # ── Persistence ────────────────────────────────────────────────────
    def save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "cash": self.cash,
            "initial_capital": self.initial_capital,
            "positions": {k: v.to_dict() for k, v in self.positions.items()},
            "trades": [t.to_dict() for t in self.trades],
        }
        (DATA_DIR / "portfolio.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False)
        )

    @classmethod
    def load(cls, config: TradingConfig | None = None) -> "Portfolio":
        cfg = config or TradingConfig()
        path = DATA_DIR / "portfolio.json"
        if path.exists():
            data = json.loads(path.read_text())
            return cls(
                cash=data["cash"],
                initial_capital=data["initial_capital"],
                positions={
                    k: Position.from_dict(v)
                    for k, v in data.get("positions", {}).items()
                },
                trades=[Trade.from_dict(t) for t in data.get("trades", [])],
                config=cfg,
            )
        return cls(
            cash=cfg.initial_capital,
            initial_capital=cfg.initial_capital,
            config=cfg,
        )


def get_stats(portfolio: Portfolio) -> dict:
    """Calculate portfolio statistics."""
    trades = portfolio.trades
    if not trades:
        return {
            "total_trades": 0,
            "win_rate": 0.0,
            "total_pnl": portfolio.total_pnl,
            "total_return_pct": portfolio.total_return,
            "max_drawdown": 0.0,
            "avg_trade_pnl": 0.0,
        }

    # Calculate realized P&L per round-trip
    buy_trades = [t for t in trades if t.side == "BUY"]
    sell_trades = [t for t in trades if t.side == "SELL"]

    wins = 0
    losses = 0
    pnls = []

    for sell in sell_trades:
        # Find matching buy (simplified: by symbol, FIFO)
        matching_buys = [b for b in buy_trades if b.symbol == sell.symbol]
        if matching_buys:
            buy = matching_buys[0]
            pnl = (sell.price - buy.price) * sell.quantity - sell.commission - buy.commission
            pnls.append(pnl)
            if pnl > 0:
                wins += 1
            else:
                losses += 1

    total_closed = wins + losses
    win_rate = (wins / total_closed * 100) if total_closed > 0 else 0.0

    return {
        "total_trades": len(trades),
        "closed_trades": total_closed,
        "wins": wins,
        "losses": losses,
        "win_rate": win_rate,
        "total_pnl": portfolio.total_pnl,
        "total_return_pct": portfolio.total_return,
        "realized_pnl": sum(pnls) if pnls else 0.0,
        "avg_trade_pnl": (sum(pnls) / len(pnls)) if pnls else 0.0,
        "best_trade": max(pnls) if pnls else 0.0,
        "worst_trade": min(pnls) if pnls else 0.0,
    }
