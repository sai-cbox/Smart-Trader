from fastapi import FastAPI, APIRouter, HTTPException, BackgroundTasks
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import yfinance as yf
import pandas as pd
import numpy as np
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Stock Trading Assistant", version="1.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Global scheduler
scheduler = AsyncIOScheduler()

# S&P 500 symbols (top 100 most popular)
SP500_TOP_100 = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B", "UNH", "JNJ",
    "JPM", "V", "PG", "XOM", "HD", "CVX", "MA", "BAC", "ABBV", "PFE",
    "AVGO", "KO", "MRK", "TMO", "COST", "PEP", "WMT", "ABT", "DHR", "LIN",
    "NKE", "TXN", "VZ", "RTX", "HON", "UPS", "T", "QCOM", "SBUX", "IBM",
    "INTC", "AMT", "SPGI", "MDT", "COP", "LOW", "INTU", "GS", "UNP", "ISRG",
    "AXP", "MS", "LMT", "BLK", "SYK", "BKNG", "ADI", "GE", "ADP", "CVS",
    "VRTX", "MDLZ", "NOW", "TJX", "CB", "MO", "ZTS", "TMUS", "CI", "SCHW",
    "FIS", "MMM", "REGN", "C", "SO", "DUK", "CL", "ITW", "CSX", "EMR",
    "BSX", "CME", "ETN", "HCA", "PLD", "ICE", "WM", "GD", "ATVI", "EQIX",
    "APD", "SHW", "CCI", "KLAC", "NSC", "AON", "CMG", "DXCM", "ADSK", "SPG"
]

# Models
class StockData(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    symbol: str
    name: str
    price: float
    volume: int
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    buy_signal: bool = False
    sell_signal: bool = False
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Portfolio(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default_user"  # For now, single user
    cash_balance: float = 100000.0  # Starting with $100k
    total_value: float = 100000.0
    stocks: Dict[str, int] = {}  # symbol -> quantity
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Trade(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default_user"
    symbol: str
    action: str  # "buy" or "sell"
    quantity: int
    price: float
    total_amount: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class TradeRequest(BaseModel):
    symbol: str
    action: str
    quantity: int

class BuySignal(BaseModel):
    symbol: str
    name: str
    price: float
    macd: float
    macd_signal: float
    signal_strength: str
    timestamp: datetime

# MACD Calculation Functions
def calculate_ema(data: pd.Series, span: int) -> pd.Series:
    """Calculate Exponential Moving Average"""
    return data.ewm(span=span).mean()

def calculate_macd(prices: pd.Series, fast=12, slow=26, signal=9):
    """Calculate MACD, Signal Line, and Histogram"""
    if len(prices) < slow + signal:
        return None, None, None
    
    fast_ema = calculate_ema(prices, fast)
    slow_ema = calculate_ema(prices, slow)
    
    macd_line = fast_ema - slow_ema
    signal_line = calculate_ema(macd_line, signal)
    histogram = macd_line - signal_line
    
    return macd_line.iloc[-1], signal_line.iloc[-1], histogram.iloc[-1]

def detect_macd_signals(macd_current, signal_current, macd_prev, signal_prev):
    """Detect MACD buy/sell signals"""
    buy_signal = False
    sell_signal = False
    
    # Buy signal: MACD crosses above Signal line
    if macd_prev <= signal_prev and macd_current > signal_current:
        buy_signal = True
    
    # Sell signal: MACD crosses below Signal line
    if macd_prev >= signal_prev and macd_current < signal_current:
        sell_signal = True
    
    return buy_signal, sell_signal

# Stock Data Functions
async def fetch_stock_data(symbol: str) -> Optional[StockData]:
    """Fetch real-time stock data and calculate MACD"""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        hist = ticker.history(period="3mo")  # Get 3 months for MACD calculation
        
        if hist.empty:
            return None
        
        current_price = float(hist['Close'].iloc[-1])
        current_volume = int(hist['Volume'].iloc[-1])
        
        # Calculate MACD
        macd, signal, histogram = calculate_macd(hist['Close'])
        
        # Get previous MACD values for signal detection
        if len(hist) >= 2:
            prev_macd, prev_signal, _ = calculate_macd(hist['Close'].iloc[:-1])
            buy_signal, sell_signal = detect_macd_signals(macd, signal, prev_macd, prev_signal)
        else:
            buy_signal, sell_signal = False, False
        
        return StockData(
            symbol=symbol,
            name=info.get('longName', symbol),
            price=current_price,
            volume=current_volume,
            market_cap=info.get('marketCap'),
            pe_ratio=info.get('trailingPE'),
            macd=macd,
            macd_signal=signal,
            macd_histogram=histogram,
            buy_signal=buy_signal,
            sell_signal=sell_signal
        )
    except Exception as e:
        logging.error(f"Error fetching data for {symbol}: {e}")
        return None

async def update_all_stocks():
    """Background task to update all stock data"""
    logging.info("Starting stock data update...")
    
    for symbol in SP500_TOP_100:
        try:
            stock_data = await fetch_stock_data(symbol)
            if stock_data:
                # Upsert stock data
                await db.stocks.replace_one(
                    {"symbol": symbol},
                    stock_data.dict(),
                    upsert=True
                )
            await asyncio.sleep(0.1)  # Small delay to avoid rate limiting
        except Exception as e:
            logging.error(f"Error updating {symbol}: {e}")
    
    logging.info("Stock data update completed")

# API Endpoints
@api_router.get("/")
async def root():
    return {"message": "Stock Trading Assistant API"}

@api_router.get("/stocks", response_model=List[StockData])
async def get_all_stocks():
    """Get all tracked stocks with current data"""
    stocks = await db.stocks.find().to_list(100)
    return [StockData(**stock) for stock in stocks]

@api_router.get("/stocks/{symbol}", response_model=StockData)
async def get_stock(symbol: str):
    """Get specific stock data"""
    stock = await db.stocks.find_one({"symbol": symbol.upper()})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    return StockData(**stock)

@api_router.get("/signals/buy", response_model=List[BuySignal])
async def get_buy_signals():
    """Get stocks with current buy signals"""
    stocks = await db.stocks.find({"buy_signal": True}).to_list(100)
    signals = []
    for stock in stocks:
        signals.append(BuySignal(
            symbol=stock["symbol"],
            name=stock["name"],
            price=stock["price"],
            macd=stock["macd"],
            macd_signal=stock["macd_signal"],
            signal_strength="Strong" if abs(stock["macd"] - stock["macd_signal"]) > 1 else "Moderate",
            timestamp=stock["last_updated"]
        ))
    return signals

@api_router.get("/portfolio", response_model=Portfolio)
async def get_portfolio():
    """Get user portfolio"""
    portfolio = await db.portfolios.find_one({"user_id": "default_user"})
    if not portfolio:
        # Create default portfolio
        new_portfolio = Portfolio()
        await db.portfolios.insert_one(new_portfolio.dict())
        return new_portfolio
    return Portfolio(**portfolio)

@api_router.post("/portfolio/trade", response_model=Trade)
async def execute_trade(trade_request: TradeRequest):
    """Execute a buy/sell trade"""
    # Get current stock price
    stock = await db.stocks.find_one({"symbol": trade_request.symbol.upper()})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    
    current_price = stock["price"]
    total_amount = current_price * trade_request.quantity
    
    # Get portfolio
    portfolio = await db.portfolios.find_one({"user_id": "default_user"})
    if not portfolio:
        portfolio = Portfolio().dict()
    
    if trade_request.action.lower() == "buy":
        # Check if user has enough cash
        if portfolio["cash_balance"] < total_amount:
            raise HTTPException(status_code=400, detail="Insufficient cash balance")
        
        # Update portfolio
        portfolio["cash_balance"] -= total_amount
        if trade_request.symbol in portfolio["stocks"]:
            portfolio["stocks"][trade_request.symbol] += trade_request.quantity
        else:
            portfolio["stocks"][trade_request.symbol] = trade_request.quantity
    
    elif trade_request.action.lower() == "sell":
        # Check if user has enough shares
        if trade_request.symbol not in portfolio["stocks"] or portfolio["stocks"][trade_request.symbol] < trade_request.quantity:
            raise HTTPException(status_code=400, detail="Insufficient shares")
        
        # Update portfolio
        portfolio["cash_balance"] += total_amount
        portfolio["stocks"][trade_request.symbol] -= trade_request.quantity
        if portfolio["stocks"][trade_request.symbol] == 0:
            del portfolio["stocks"][trade_request.symbol]
    
    else:
        raise HTTPException(status_code=400, detail="Invalid action. Use 'buy' or 'sell'")
    
    # Calculate total portfolio value
    total_stock_value = 0
    for symbol, quantity in portfolio["stocks"].items():
        stock_data = await db.stocks.find_one({"symbol": symbol})
        if stock_data:
            total_stock_value += stock_data["price"] * quantity
    
    portfolio["total_value"] = portfolio["cash_balance"] + total_stock_value
    portfolio["last_updated"] = datetime.now(timezone.utc)
    
    # Update portfolio in database
    await db.portfolios.replace_one(
        {"user_id": "default_user"},
        portfolio,
        upsert=True
    )
    
    # Create trade record
    trade = Trade(
        symbol=trade_request.symbol.upper(),
        action=trade_request.action.lower(),
        quantity=trade_request.quantity,
        price=current_price,
        total_amount=total_amount
    )
    
    await db.trades.insert_one(trade.dict())
    return trade

@api_router.get("/trades", response_model=List[Trade])
async def get_trades():
    """Get trade history"""
    trades = await db.trades.find().sort("timestamp", -1).to_list(100)
    return [Trade(**trade) for trade in trades]

@api_router.post("/stocks/update")
async def trigger_stock_update(background_tasks: BackgroundTasks):
    """Manually trigger stock data update"""
    background_tasks.add_task(update_all_stocks)
    return {"message": "Stock update triggered"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    """Initialize the application"""
    # Start scheduler for hourly updates
    scheduler.add_job(
        update_all_stocks,
        "interval",
        hours=1,
        id="stock_update_job"
    )
    scheduler.start()
    logger.info("Stock Trading Assistant started with hourly updates")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    scheduler.shutdown()
    client.close()
    logger.info("Stock Trading Assistant stopped")