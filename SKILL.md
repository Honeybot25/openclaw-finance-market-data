---
name: finance-market-data
description: Fetch US stock and crypto market data. Use when user needs real-time or historical price data for stocks (yfinance) or cryptocurrencies (CoinGecko).
---

# Finance Market Data Skill

## Overview

Clean, proprietary market data skill for US equities and cryptocurrencies. No external dependencies on Chinese data sources. Uses yfinance (Yahoo Finance) for stocks and CoinGecko API for crypto.

## Capabilities

### 1. Stock Data (US Markets)

**Tool:** `scripts/market_data.py` → `StockDataTool`

- `get_current_price(ticker)` - Latest price, change, volume
- `get_historical(ticker, days=30)` - OHLCV DataFrame
- `get_info(ticker)` - Market cap, sector, company info

**Example:**
```python
from scripts.market_data import StockDataTool
tool = StockDataTool()
price = tool.get_current_price("AAPL")
# Returns: {'ticker': 'AAPL', 'price': 175.43, 'change_pct': 1.23, 'volume': 54200000}
```

### 2. Crypto Data

**Tool:** `scripts/market_data.py` → `CryptoDataTool`

- `get_current_price(coin_id)` - Latest USD price, 24h change
- `get_historical(coin_id, days=30)` - OHLCV DataFrame
- `get_market_data(coin_id)` - Market cap, volume, supply

**Example:**
```python
from scripts.market_data import CryptoDataTool
tool = CryptoDataTool()
price = tool.get_current_price("bitcoin")
# Returns: {'coin': 'bitcoin', 'price': 43250.00, 'change_24h': -2.1}
```

### 3. Database Caching

All fetched data is cached to SQLite (`~/.openclaw/skills/finance-market-data/data/market_cache.db`) for:
- Speed (avoid re-fetching)
- Offline access
- Historical analysis

Auto-cleanup: Data older than 90 days purged weekly.

## Dependencies

```
yfinance>=0.2.28
requests>=2.31.0
pandas>=2.0.0
sqlite3 (built-in)
```

Install: `pip install -r requirements.txt`

## Data Sources

| Asset Type | Source | Rate Limit | Notes |
|------------|--------|------------|-------|
| US Stocks | Yahoo Finance (yfinance) | ~2000/hour | Unofficial but reliable |
| Crypto | CoinGecko API | 10-30 calls/min (free) | No API key required |

## Limitations

- **Stocks:** US markets only (NYSE, NASDAQ). No international exchanges.
- **Real-time:** 15-min delayed for stocks (Yahoo standard)
- **Crypto:** Top 5000 coins supported
- **No options/futures data** — use separate skill if needed

## Security

- No external API keys required (free tiers)
- Local SQLite storage only
- No data sent to external servers beyond source APIs
- No Chinese data sources or dependencies

## Roadmap

- [x] Stock price fetching
- [x] Crypto price fetching  
- [ ] Batch multi-ticker queries
- [ ] Technical indicators (SMA, EMA, RSI)
- [ ] Options chain data
- [ ] News sentiment integration

---
*Built by Honey's TradingBot*  
*Repo: github.com/ro9232/openclaw-finance-skills*
