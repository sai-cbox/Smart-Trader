import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card';
import { Button } from './components/ui/button';
import { Badge } from './components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs';
import { Alert, AlertDescription } from './components/ui/alert';
import { Input } from './components/ui/input';
import { Label } from './components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './components/ui/select';
import { TrendingUp, TrendingDown, DollarSign, Activity, RefreshCw, ShoppingCart, Wallet } from 'lucide-react';
import { toast, Toaster } from 'sonner';
import './App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const Dashboard = () => {
  const [stocks, setStocks] = useState([]);
  const [buySignals, setBuySignals] = useState([]);
  const [portfolio, setPortfolio] = useState(null);
  const [trades, setTrades] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedStock, setSelectedStock] = useState('');
  const [tradeQuantity, setTradeQuantity] = useState(1);
  const [tradeAction, setTradeAction] = useState('buy');

  const fetchData = async () => {
    try {
      setLoading(true);
      const [stocksRes, signalsRes, portfolioRes, tradesRes] = await Promise.all([
        axios.get(`${API}/stocks`),
        axios.get(`${API}/signals/buy`),
        axios.get(`${API}/portfolio`),
        axios.get(`${API}/trades`)
      ]);

      setStocks(stocksRes.data);
      setBuySignals(signalsRes.data);
      setPortfolio(portfolioRes.data);
      setTrades(tradesRes.data.slice(0, 10)); // Show last 10 trades
    } catch (error) {
      console.error('Error fetching data:', error);
      toast.error('Failed to fetch data');
    } finally {
      setLoading(false);
    }
  };

  const refreshData = async () => {
    try {
      await axios.post(`${API}/stocks/update`);
      toast.success('Stock data refresh triggered');
      setTimeout(fetchData, 3000); // Refresh UI after 3 seconds
    } catch (error) {
      toast.error('Failed to refresh data');
    }
  };

  const executeTrade = async () => {
    if (!selectedStock || !tradeQuantity) {
      toast.error('Please select a stock and quantity');
      return;
    }

    try {
      await axios.post(`${API}/portfolio/trade`, {
        symbol: selectedStock,
        action: tradeAction,
        quantity: parseInt(tradeQuantity)
      });

      toast.success(`${tradeAction === 'buy' ? 'Bought' : 'Sold'} ${tradeQuantity} shares of ${selectedStock}`);
      fetchData(); // Refresh data
      setTradeQuantity(1);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Trade failed');
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 flex items-center justify-center">
        <div className="text-center">
          <RefreshCw className="h-8 w-8 animate-spin mx-auto mb-4 text-emerald-600" />
          <p className="text-slate-600">Loading market data...</p>
        </div>
      </div>
    );
  }

  const topStocks = stocks.slice(0, 8);
  const profitLoss = portfolio ? portfolio.total_value - 100000 : 0;
  const profitLossPercent = portfolio ? ((portfolio.total_value - 100000) / 100000 * 100).toFixed(2) : 0;

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-4xl font-bold text-slate-800 mb-2">Stock Trading Assistant</h1>
            <p className="text-slate-600">AI-powered MACD analysis and trading simulation</p>
          </div>
          <Button onClick={refreshData} className="bg-emerald-600 hover:bg-emerald-700">
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh Data
          </Button>
        </div>

        {/* Portfolio Overview */}
        {portfolio && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
            <Card className="bg-white shadow-lg border-0">
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-medium text-slate-500">Total Value</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-slate-800">
                  ${portfolio.total_value.toLocaleString()}
                </div>
              </CardContent>
            </Card>
            
            <Card className="bg-white shadow-lg border-0">
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-medium text-slate-500">Cash Balance</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-slate-800">
                  ${portfolio.cash_balance.toLocaleString()}
                </div>
              </CardContent>
            </Card>
            
            <Card className="bg-white shadow-lg border-0">
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-medium text-slate-500">P&L</CardTitle>
              </CardHeader>
              <CardContent>
                <div className={`text-2xl font-bold ${profitLoss >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                  {profitLoss >= 0 ? '+' : ''}${profitLoss.toLocaleString()}
                </div>
                <div className={`text-sm ${profitLoss >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                  {profitLossPercent >= 0 ? '+' : ''}{profitLossPercent}%
                </div>
              </CardContent>
            </Card>
            
            <Card className="bg-white shadow-lg border-0">
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-medium text-slate-500">Holdings</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-slate-800">
                  {Object.keys(portfolio.stocks).length}
                </div>
                <div className="text-sm text-slate-500">Different stocks</div>
              </CardContent>
            </Card>
          </div>
        )}

        <Tabs defaultValue="signals" className="w-full">
          <TabsList className="grid w-full grid-cols-4 bg-white">
            <TabsTrigger value="signals">Buy Signals</TabsTrigger>
            <TabsTrigger value="stocks">All Stocks</TabsTrigger>
            <TabsTrigger value="trade">Trade</TabsTrigger>
            <TabsTrigger value="history">Trade History</TabsTrigger>
          </TabsList>

          <TabsContent value="signals" className="space-y-4">
            <Card className="bg-white shadow-lg border-0">
              <CardHeader>
                <CardTitle className="flex items-center">
                  <TrendingUp className="h-5 w-5 mr-2 text-emerald-600" />
                  Current Buy Signals
                </CardTitle>
                <CardDescription>
                  Stocks showing MACD bullish crossover signals
                </CardDescription>
              </CardHeader>
              <CardContent>
                {buySignals.length === 0 ? (
                  <Alert>
                    <Activity className="h-4 w-4" />
                    <AlertDescription>
                      No buy signals detected at the moment. Check back later or refresh data.
                    </AlertDescription>
                  </Alert>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                    {buySignals.map((signal) => (
                      <Card key={signal.symbol} className="border border-emerald-200 bg-emerald-50">
                        <CardHeader className="pb-3">
                          <div className="flex items-center justify-between">
                            <CardTitle className="text-lg">{signal.symbol}</CardTitle>
                            <Badge variant="secondary" className="bg-emerald-100 text-emerald-800">
                              {signal.signal_strength}
                            </Badge>
                          </div>
                        </CardHeader>
                        <CardContent>
                          <div className="space-y-2">
                            <div className="flex justify-between">
                              <span className="text-sm text-slate-600">Price:</span>
                              <span className="font-semibold">${signal.price.toFixed(2)}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-sm text-slate-600">MACD:</span>
                              <span className="font-semibold">{signal.macd.toFixed(3)}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-sm text-slate-600">Signal:</span>
                              <span className="font-semibold">{signal.macd_signal.toFixed(3)}</span>
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="stocks" className="space-y-4">
            <Card className="bg-white shadow-lg border-0">
              <CardHeader>
                <CardTitle>Market Overview</CardTitle>
                <CardDescription>Top 100 S&P 500 stocks with MACD analysis</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {topStocks.map((stock) => (
                    <Card key={stock.symbol} className="border-slate-200">
                      <CardHeader className="pb-3">
                        <div className="flex items-center justify-between">
                          <CardTitle className="text-lg">{stock.symbol}</CardTitle>
                          {stock.buy_signal && (
                            <Badge className="bg-emerald-100 text-emerald-800">Buy</Badge>
                          )}
                          {stock.sell_signal && (
                            <Badge variant="destructive">Sell</Badge>
                          )}
                        </div>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-2">
                          <div className="flex justify-between">
                            <span className="text-sm text-slate-600">Price:</span>
                            <span className="font-semibold">${stock.price.toFixed(2)}</span>
                          </div>
                          {stock.macd && (
                            <div className="flex justify-between">
                              <span className="text-sm text-slate-600">MACD:</span>
                              <span className="font-semibold">{stock.macd.toFixed(3)}</span>
                            </div>
                          )}
                          <div className="flex justify-between">
                            <span className="text-sm text-slate-600">Volume:</span>
                            <span className="font-semibold">{stock.volume.toLocaleString()}</span>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="trade" className="space-y-4">
            <Card className="bg-white shadow-lg border-0">
              <CardHeader>
                <CardTitle className="flex items-center">
                  <ShoppingCart className="h-5 w-5 mr-2" />
                  Execute Trade
                </CardTitle>
                <CardDescription>Buy or sell stocks with your virtual portfolio</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="stock-select">Stock Symbol</Label>
                    <Select value={selectedStock} onValueChange={setSelectedStock}>
                      <SelectTrigger>
                        <SelectValue placeholder="Select a stock" />
                      </SelectTrigger>
                      <SelectContent>
                        {stocks.map((stock) => (
                          <SelectItem key={stock.symbol} value={stock.symbol}>
                            {stock.symbol} - ${stock.price.toFixed(2)}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <div className="space-y-2">
                    <Label htmlFor="action">Action</Label>
                    <Select value={tradeAction} onValueChange={setTradeAction}>
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="buy">Buy</SelectItem>
                        <SelectItem value="sell">Sell</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <div className="space-y-2">
                    <Label htmlFor="quantity">Quantity</Label>
                    <Input
                      id="quantity"
                      type="number"
                      min="1"
                      value={tradeQuantity}
                      onChange={(e) => setTradeQuantity(e.target.value)}
                    />
                  </div>
                  
                  <div className="flex items-end">
                    <Button onClick={executeTrade} className="w-full bg-emerald-600 hover:bg-emerald-700">
                      {tradeAction === 'buy' ? 'Buy' : 'Sell'} Stock
                    </Button>
                  </div>
                </div>
                
                {selectedStock && (
                  <div className="p-4 bg-slate-50 rounded-lg">
                    <p className="text-sm text-slate-600">
                      Estimated total: ${((stocks.find(s => s.symbol === selectedStock)?.price || 0) * tradeQuantity).toFixed(2)}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="history" className="space-y-4">
            <Card className="bg-white shadow-lg border-0">
              <CardHeader>
                <CardTitle className="flex items-center">
                  <Wallet className="h-5 w-5 mr-2" />
                  Trade History
                </CardTitle>
                <CardDescription>Your recent trading activity</CardDescription>
              </CardHeader>
              <CardContent>
                {trades.length === 0 ? (
                  <Alert>
                    <Activity className="h-4 w-4" />
                    <AlertDescription>
                      No trades executed yet. Start trading to see your history here.
                    </AlertDescription>
                  </Alert>
                ) : (
                  <div className="space-y-3">
                    {trades.map((trade) => (
                      <div key={trade.id} className="flex items-center justify-between p-3 border rounded-lg">
                        <div className="flex items-center space-x-3">
                          {trade.action === 'buy' ? (
                            <TrendingUp className="h-4 w-4 text-emerald-600" />
                          ) : (
                            <TrendingDown className="h-4 w-4 text-red-600" />
                          )}
                          <div>
                            <p className="font-semibold">{trade.symbol}</p>
                            <p className="text-sm text-slate-600">
                              {trade.action.toUpperCase()} {trade.quantity} shares
                            </p>
                          </div>
                        </div>
                        <div className="text-right">
                          <p className="font-semibold">${trade.price.toFixed(2)}</p>
                          <p className="text-sm text-slate-600">
                            Total: ${trade.total_amount.toFixed(2)}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
};

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Dashboard />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-right" richColors />
    </div>
  );
}

export default App;