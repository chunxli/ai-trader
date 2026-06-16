"""CLI entry point for AI Trader."""

from __future__ import annotations

import click

from ai_trader.config import AppConfig


@click.group(invoke_without_command=True)
@click.pass_context
def main(ctx: click.Context) -> None:
    """🤖 AI Trader — AI 量化模拟交易终端"""
    ctx.ensure_object(dict)
    ctx.obj["config"] = AppConfig.load()

    if ctx.invoked_subcommand is None:
        # Default: launch TUI
        ctx.invoke(run)


@main.command()
@click.option("--capital", type=float, help="初始资金")
@click.pass_context
def run(ctx: click.Context, capital: float | None = None) -> None:
    """启动交易终端 (TUI)"""
    config: AppConfig = ctx.obj["config"]
    if capital:
        config.trading.initial_capital = capital

    from ai_trader.ui import AITraderApp

    app = AITraderApp(config=config)
    app.run()


@main.command()
@click.argument("symbol")
@click.option("--period", default="6mo", help="数据周期 (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y)")
@click.option("--interval", default="1d", help="K线间隔 (1m, 5m, 15m, 1h, 1d)")
def analyze(symbol: str, period: str, interval: str) -> None:
    """分析股票趋势"""
    from rich.console import Console
    from rich.panel import Panel

    from ai_trader.config import AppConfig
    from ai_trader.data import fetch_stock
    from ai_trader.strategy import analyze as ai_analyze

    console = Console()
    config = AppConfig.load()

    with console.status(f"获取 {symbol} 数据..."):
        data = fetch_stock(symbol, period=period, interval=interval)

    console.print(
        Panel(
            f"[bold]{data.name}[/] ({data.symbol})\n"
            f"最新价: {data.latest_price:.2f} {data.currency}\n"
            f"区间收益: {data.period_return:+.2%}",
            title="📊 行情",
        )
    )

    with console.status("AI 分析中..."):
        result = ai_analyze(symbol, data.df, config.ai)

    console.print(
        Panel(
            f"信号: {result.signal.emoji} [bold]{result.signal.label}[/]\n"
            f"置信度: {result.confidence:.0%}\n"
            f"风险: {result.risk_level}\n\n"
            f"{result.reasoning}\n\n"
            f"关键因素:\n" + "\n".join(f"  • {f}" for f in result.key_factors),
            title="🤖 AI 分析",
        )
    )


@main.command()
def portfolio() -> None:
    """查看投资组合"""
    from rich.console import Console
    from rich.table import Table

    from ai_trader.trading import Portfolio, get_stats

    console = Console()
    config = AppConfig.load()
    p = Portfolio.load(config.trading)
    stats = get_stats(p)

    # Summary
    pnl_color = "green" if p.total_pnl >= 0 else "red"
    console.print(f"\n💰 总资产: [bold]{p.total_value:,.2f}[/]")
    console.print(f"   可用资金: {p.cash:,.2f}")
    console.print(f"   总收益: [{pnl_color}]{p.total_pnl:+,.2f} ({p.total_return:+.2f}%)[/]")

    # Positions
    if p.positions:
        table = Table(title="💼 持仓")
        table.add_column("代码")
        table.add_column("数量", justify="right")
        table.add_column("成本", justify="right")
        table.add_column("现价", justify="right")
        table.add_column("盈亏", justify="right")
        table.add_column("盈亏%", justify="right")

        for pos in p.positions.values():
            color = "green" if pos.unrealized_pnl >= 0 else "red"
            table.add_row(
                pos.symbol,
                str(pos.quantity),
                f"{pos.avg_cost:.2f}",
                f"{pos.current_price:.2f}",
                f"[{color}]{pos.unrealized_pnl:+,.2f}[/]",
                f"[{color}]{pos.unrealized_pnl_pct:+.2f}%[/]",
            )
        console.print(table)
    else:
        console.print("\n[dim]暂无持仓[/]")

    console.print(f"\n📊 交易统计: {stats['total_trades']} 笔交易, 胜率 {stats['win_rate']:.1f}%")


@main.command()
@click.option("--provider", type=click.Choice(["copilot", "azure"]), help="AI 提供商")
@click.option("--api-key", help="API Key")
@click.option("--endpoint", help="API Endpoint")
@click.option("--model", help="模型名称")
@click.option("--deployment", help="Azure Deployment 名称")
@click.option("--capital", type=float, help="初始资金")
def config(
    provider: str | None,
    api_key: str | None,
    endpoint: str | None,
    model: str | None,
    deployment: str | None,
    capital: float | None,
) -> None:
    """配置 AI Trader"""
    from rich.console import Console

    console = Console()
    cfg = AppConfig.load()

    if provider:
        cfg.ai.provider = provider
    if api_key:
        if cfg.ai.provider == "azure":
            cfg.ai.azure_api_key = api_key
        else:
            cfg.ai.copilot_api_key = api_key
    if endpoint:
        if cfg.ai.provider == "azure":
            cfg.ai.azure_endpoint = endpoint
        else:
            cfg.ai.copilot_endpoint = endpoint
    if model:
        cfg.ai.copilot_model = model
    if deployment:
        cfg.ai.azure_deployment = deployment
    if capital:
        cfg.trading.initial_capital = capital

    cfg.save()
    console.print("[green]✓ 配置已保存[/]")
    console.print(f"  AI: {cfg.ai.provider}")
    console.print(f"  资金: {cfg.trading.initial_capital:,.2f}")


@main.command()
@click.argument("symbol")
@click.option("--strategy", type=click.Choice(["sma_cross", "rsi", "macd", "bollinger"]), default="sma_cross", help="回测策略")
@click.option("--period", default="1y", help="回测周期")
def backtest(symbol: str, strategy: str, period: str) -> None:
    """回测模拟交易策略"""
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    from ai_trader.analysis.backtest import STRATEGIES, run_backtest
    from ai_trader.data import fetch_stock

    console = Console()
    config = AppConfig.load()

    with console.status(f"获取 {symbol} 数据 ({period})..."):
        data = fetch_stock(symbol, period=period)

    with console.status(f"回测中 ({STRATEGIES[strategy][0]})..."):
        result = run_backtest(
            symbol=data.symbol,
            df=data.df,
            strategy_name=strategy,
            initial_capital=config.trading.initial_capital,
            config=config.trading,
        )

    ret_color = "green" if result.total_return >= 0 else "red"
    console.print(
        Panel(
            f"策略: [bold]{STRATEGIES[strategy][0]}[/]\n"
            f"期间: {result.start_date} → {result.end_date}\n"
            f"初始资金: {result.initial_capital:,.2f}\n"
            f"最终净值: [{ret_color}]{result.final_value:,.2f}[/]\n"
            f"总收益: [{ret_color}]{result.total_return:+.2f}%[/]\n"
            f"最大回撤: {result.max_drawdown:.2f}%\n"
            f"夏普比率: {result.sharpe_ratio:.2f}\n"
            f"总交易: {result.total_trades} 笔, 胜率: {result.win_rate:.1f}%",
            title=f"📈 回测结果 — {data.name} ({data.symbol})",
        )
    )


@main.command()
def reset() -> None:
    """重置投资组合"""
    from rich.console import Console

    from ai_trader.config import DATA_DIR

    console = Console()
    portfolio_file = DATA_DIR / "portfolio.json"
    if portfolio_file.exists():
        portfolio_file.unlink()
    console.print("[green]✓ 投资组合已重置[/]")


if __name__ == "__main__":
    main()
