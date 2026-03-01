"""
Finance Market Data Tool
Clean implementation for US stocks (yfinance) and crypto (CoinGecko)
"""

import os
import sqlite3
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path

import pandas as pd
import requests
from loguru import logger

# Data directory setup
DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "market_cache.db"


class DatabaseManager:
    """SQLite manager for market data caching"""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize database tables"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS stock_prices (
                    ticker TEXT,
                    date TEXT,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    volume INTEGER,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (ticker, date)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS crypto_prices (
                    coin_id TEXT,
                    date TEXT,
                    price REAL,
                    market_cap REAL,
                    volume REAL,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (coin_id, date)
                )
            """)
            conn.commit()
    
    def save_stock_prices(self, ticker: str, df: pd.DataFrame):
        """Save stock price data to cache"""
        with sqlite3.connect(self.db_path) as conn:
            df_copy = df.copy()
            df_copy['ticker'] = ticker
            df_copy.to_sql('stock_prices', conn, if_exists='append', index=False)
    
    def get_cached_stock(self, ticker: str, days: int = 30) -> Optional[pd.DataFrame]:
        """Retrieve cached stock data if fresh (< 1 hour)"""
        cutoff = datetime.now() - timedelta(hours=1)
        with sqlite3.connect(self.db_path) as conn:
            query = """
                SELECT * FROM stock_prices 
                WHERE ticker = ? 
                AND fetched_at > ?
                ORDER BY date DESC
                LIMIT ?
            """
            df = pd.read_sql(query, conn, params=(ticker, cutoff, days))
            return df if not df.empty else None


class StockDataTool:
    """US Stock data via yfinance"""
    
    def __init__(self):
        self.db = DatabaseManager()
        try:
            import yfinance as yf
            self.yf = yf
        except ImportError:
            logger.error("yfinance not installed. Run: pip install yfinance")
            raise
    
    def get_current_price(self, ticker: str) -> Dict:
        """Get current stock price and basic stats"""
        try:
            stock = self.yf.Ticker(ticker.upper())
            info = stock.info
            hist = stock.history(period="2d")
            
            if hist.empty:
                return {"error": f"No data for {ticker}"}
            
            latest = hist.iloc[-1]
            prev = hist.iloc[-2] if len(hist) > 1 else latest
            
            change = latest['Close'] - prev['Close']
            change_pct = (change / prev['Close']) * 100 if prev['Close'] != 0 else 0
            
            return {
                "ticker": ticker.upper(),
                "price": round(latest['Close'], 2),
                "change": round(change, 2),
                "change_pct": round(change_pct, 2),
                "volume": int(latest['Volume']),
                "market_cap": info.get('marketCap'),
                "sector": info.get('sector'),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error fetching {ticker}: {e}")
            return {"error": str(e)}
    
    def get_historical(self, ticker: str, days: int = 30) -> pd.DataFrame:
        """Get historical OHLCV data"""
        # Check cache first
        cached = self.db.get_cached_stock(ticker, days)
        if cached is not None and len(cached) >= days * 0.9:
            logger.info(f"Using cached data for {ticker}")
            return cached.sort_values('date')
        
        # Fetch from yfinance
        try:
            stock = self.yf.Ticker(ticker.upper())
            hist = stock.history(period=f"{days}d")
            
            if hist.empty:
                return pd.DataFrame()
            
            # Standardize columns
            hist = hist.reset_index()
            hist.columns = [c.lower().replace(' ', '_') for c in hist.columns]
            hist = hist.rename(columns={
                'datetime': 'date',
                'open': 'open',
                'high': 'high',
                'low': 'low',
                'close': 'close',
                'volume': 'volume'
            })
            
            # Save to cache
            self.db.save_stock_prices(ticker, hist)
            
            return hist
            
        except Exception as e:
            logger.error(f"Error fetching historical {ticker}: {e}")
            return pd.DataFrame()


class CryptoDataTool:
    """Crypto data via CoinGecko (free tier, no API key)"""
    
    BASE_URL = "https://api.coingecko.com/api/v3"
    
    def __init__(self):
        self.db = DatabaseManager()
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "OpenClaw-FinanceSkill/1.0"
        })
    
    def get_current_price(self, coin_id: str) -> Dict:
        """Get current crypto price"""
        try:
            url = f"{self.BASE_URL}/simple/price"
            params = {
                "ids": coin_id.lower(),
                "vs_currencies": "usd",
                "include_24hr_change": "true",
                "include_market_cap": "true",
                "include_24hr_vol": "true"
            }
            
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if coin_id.lower() not in data:
                return {"error": f"Coin {coin_id} not found"}
            
            coin_data = data[coin_id.lower()]
            return {
                "coin": coin_id.lower(),
                "price_usd": coin_data.get("usd"),
                "change_24h_pct": coin_data.get("usd_24h_change"),
                "market_cap_usd": coin_data.get("usd_market_cap"),
                "volume_24h_usd": coin_data.get("usd_24h_vol"),
                "timestamp": datetime.now().isoformat()
            }
            
        except requests.RequestException as e:
            logger.error(f"Error fetching crypto {coin_id}: {e}")
            return {"error": str(e)}
    
    def get_historical(self, coin_id: str, days: int = 30) -> pd.DataFrame:
        """Get historical price data"""
        try:
            url = f"{self.BASE_URL}/coins/{coin_id.lower()}/market_chart"
            params = {
                "vs_currency": "usd",
                "days": days,
                "interval": "daily" if days > 30 else "hourly"
            }
            
            response = self.session.get(url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            prices = data.get("prices", [])
            if not prices:
                return pd.DataFrame()
            
            df = pd.DataFrame(prices, columns=["timestamp", "price"])
            df['date'] = pd.to_datetime(df['timestamp'], unit='ms')
            df = df.drop('timestamp', axis=1)
            
            return df
            
        except requests.RequestException as e:
            logger.error(f"Error fetching historical crypto {coin_id}: {e}")
            return pd.DataFrame()


# Quick test function
def test_tools():
    """Test both tools"""
    print("Testing StockDataTool...")
    stock_tool = StockDataTool()
    aapl = stock_tool.get_current_price("AAPL")
    print(f"AAPL: {json.dumps(aapl, indent=2)}")
    
    print("\nTesting CryptoDataTool...")
    crypto_tool = CryptoDataTool()
    btc = crypto_tool.get_current_price("bitcoin")
    print(f"Bitcoin: {json.dumps(btc, indent=2)}")


if __name__ == "__main__":
    test_tools()
