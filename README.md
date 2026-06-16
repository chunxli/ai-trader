# AI Trader 🤖

AI 驱动的量化模拟交易终端，漂亮的 Terminal UI。

## 功能

- 📊 **实时行情** — YFinance 数据源，支持纳斯达克 + 沪深300 ETF
- 🤖 **AI 分析** — 接入 GitHub Copilot / Azure OpenAI，智能判断买卖时机
- 💰 **模拟交易** — 虚拟资金账户，一键买入卖出
- 📈 **终端图表** — 精美的终端 K 线图 + 均线
- 📊 **收益统计** — 胜率、总收益、最佳/最差交易

## 安装

```bash
cd ai-trader
pip install -e .
```

## 配置 AI

```bash
# GitHub Copilot
ai-trader config --provider copilot --api-key YOUR_KEY

# Azure OpenAI
ai-trader config --provider azure --api-key YOUR_KEY --endpoint YOUR_ENDPOINT --deployment YOUR_DEPLOYMENT
```

## 使用

```bash
# 启动交易终端 (TUI)
ai-trader

# 分析股票
ai-trader analyze AAPL
ai-trader analyze 510300.SS --period 1y

# 查看组合
ai-trader portfolio

# 重置
ai-trader reset
```

## 快捷键 (TUI)

| 键 | 功能 |
|----|------|
| `r` | 刷新行情 |
| `a` | AI 分析 |
| `b` | 买入 |
| `s` | 卖出 |
| `1` | 自选股 |
| `2` | 持仓 |
| `3` | 交易记录 |
| `q` | 退出 |

## 支持的标的

- 🇺🇸 美股: AAPL, MSFT, NVDA, QQQ, SPY...
- 🇨🇳 A股 ETF: 510300.SS (沪深300), 510500.SS (中证500)...
