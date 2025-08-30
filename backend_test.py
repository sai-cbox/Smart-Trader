import requests
import sys
import json
from datetime import datetime

class StockTradingAPITester:
    def __init__(self, base_url="https://market-signal-9.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.portfolio_data = None
        self.stocks_data = None

    def run_test(self, name, method, endpoint, expected_status, data=None, validate_response=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)

            print(f"   Status Code: {response.status_code}")
            
            success = response.status_code == expected_status
            if success:
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                    
                    # Run custom validation if provided
                    if validate_response:
                        validation_result = validate_response(response_data)
                        if not validation_result:
                            success = False
                            print(f"   ❌ Validation failed")
                        else:
                            print(f"   ✅ Validation passed")
                    
                    if success:
                        self.tests_passed += 1
                        print(f"✅ {name} - PASSED")
                        return True, response_data
                    else:
                        print(f"❌ {name} - FAILED (validation)")
                        return False, {}
                        
                except json.JSONDecodeError:
                    print(f"   Response Text: {response.text[:200]}...")
                    if success:
                        self.tests_passed += 1
                        print(f"✅ {name} - PASSED")
                    return success, {}
            else:
                print(f"   Expected: {expected_status}, Got: {response.status_code}")
                print(f"   Response: {response.text[:200]}...")
                print(f"❌ {name} - FAILED")
                return False, {}

        except Exception as e:
            print(f"   Error: {str(e)}")
            print(f"❌ {name} - FAILED")
            return False, {}

    def validate_stocks_response(self, data):
        """Validate stocks endpoint response"""
        if not isinstance(data, list):
            print("   Stocks response should be a list")
            return False
        
        if len(data) == 0:
            print("   No stocks found in response")
            return False
            
        # Check first stock structure
        stock = data[0]
        required_fields = ['symbol', 'name', 'price', 'volume']
        for field in required_fields:
            if field not in stock:
                print(f"   Missing required field: {field}")
                return False
        
        # Validate MACD fields if present
        if 'macd' in stock and stock['macd'] is not None:
            if not isinstance(stock['macd'], (int, float)):
                print(f"   MACD should be numeric, got: {type(stock['macd'])}")
                return False
        
        print(f"   Found {len(data)} stocks")
        print(f"   Sample stock: {stock['symbol']} - ${stock['price']}")
        return True

    def validate_buy_signals_response(self, data):
        """Validate buy signals endpoint response"""
        if not isinstance(data, list):
            print("   Buy signals response should be a list")
            return False
        
        print(f"   Found {len(data)} buy signals")
        
        if len(data) > 0:
            signal = data[0]
            required_fields = ['symbol', 'name', 'price', 'macd', 'macd_signal', 'signal_strength']
            for field in required_fields:
                if field not in signal:
                    print(f"   Missing required field in buy signal: {field}")
                    return False
            
            # Validate MACD > Signal for buy signal
            if signal['macd'] <= signal['macd_signal']:
                print(f"   Invalid buy signal: MACD ({signal['macd']}) should be > Signal ({signal['macd_signal']})")
                return False
                
            print(f"   Sample buy signal: {signal['symbol']} - MACD: {signal['macd']:.3f}, Signal: {signal['macd_signal']:.3f}")
        
        return True

    def validate_portfolio_response(self, data):
        """Validate portfolio endpoint response"""
        required_fields = ['cash_balance', 'total_value', 'stocks']
        for field in required_fields:
            if field not in data:
                print(f"   Missing required field in portfolio: {field}")
                return False
        
        if not isinstance(data['stocks'], dict):
            print("   Portfolio stocks should be a dictionary")
            return False
            
        print(f"   Cash Balance: ${data['cash_balance']:,.2f}")
        print(f"   Total Value: ${data['total_value']:,.2f}")
        print(f"   Holdings: {len(data['stocks'])} different stocks")
        
        return True

    def validate_trades_response(self, data):
        """Validate trades endpoint response"""
        if not isinstance(data, list):
            print("   Trades response should be a list")
            return False
        
        print(f"   Found {len(data)} trades in history")
        
        if len(data) > 0:
            trade = data[0]
            required_fields = ['symbol', 'action', 'quantity', 'price', 'total_amount']
            for field in required_fields:
                if field not in trade:
                    print(f"   Missing required field in trade: {field}")
                    return False
            
            print(f"   Latest trade: {trade['action'].upper()} {trade['quantity']} {trade['symbol']} @ ${trade['price']:.2f}")
        
        return True

    def test_basic_endpoints(self):
        """Test all basic GET endpoints"""
        print("=" * 60)
        print("TESTING BASIC API ENDPOINTS")
        print("=" * 60)
        
        # Test root endpoint
        success, _ = self.run_test("API Root", "GET", "", 200)
        
        # Test stocks endpoint
        success, self.stocks_data = self.run_test(
            "Get All Stocks", 
            "GET", 
            "stocks", 
            200, 
            validate_response=self.validate_stocks_response
        )
        
        # Test buy signals endpoint
        success, _ = self.run_test(
            "Get Buy Signals", 
            "GET", 
            "signals/buy", 
            200,
            validate_response=self.validate_buy_signals_response
        )
        
        # Test portfolio endpoint
        success, self.portfolio_data = self.run_test(
            "Get Portfolio", 
            "GET", 
            "portfolio", 
            200,
            validate_response=self.validate_portfolio_response
        )
        
        # Test trades endpoint
        success, _ = self.run_test(
            "Get Trade History", 
            "GET", 
            "trades", 
            200,
            validate_response=self.validate_trades_response
        )

    def test_trading_functionality(self):
        """Test trading endpoints"""
        print("\n" + "=" * 60)
        print("TESTING TRADING FUNCTIONALITY")
        print("=" * 60)
        
        if not self.stocks_data or not self.portfolio_data:
            print("❌ Cannot test trading - missing stocks or portfolio data")
            return
        
        # Find a stock to trade
        test_stock = None
        for stock in self.stocks_data[:5]:  # Check first 5 stocks
            if stock['price'] > 0:
                test_stock = stock
                break
        
        if not test_stock:
            print("❌ No valid stock found for trading test")
            return
        
        print(f"\n📊 Testing with stock: {test_stock['symbol']} @ ${test_stock['price']:.2f}")
        
        # Test buying stock
        trade_data = {
            "symbol": test_stock['symbol'],
            "action": "buy",
            "quantity": 1
        }
        
        success, trade_response = self.run_test(
            f"Buy 1 share of {test_stock['symbol']}", 
            "POST", 
            "portfolio/trade", 
            200,
            data=trade_data
        )
        
        if success:
            # Verify portfolio updated
            success, updated_portfolio = self.run_test(
                "Get Updated Portfolio", 
                "GET", 
                "portfolio", 
                200,
                validate_response=self.validate_portfolio_response
            )
            
            if success and updated_portfolio:
                # Check if cash decreased and stock was added
                original_cash = self.portfolio_data['cash_balance']
                new_cash = updated_portfolio['cash_balance']
                expected_cost = test_stock['price'] * 1
                
                if abs((original_cash - new_cash) - expected_cost) < 0.01:
                    print(f"✅ Cash balance correctly updated: ${original_cash:.2f} -> ${new_cash:.2f}")
                    self.tests_passed += 1
                else:
                    print(f"❌ Cash balance incorrect: Expected decrease of ${expected_cost:.2f}, got ${original_cash - new_cash:.2f}")
                
                self.tests_run += 1
                
                # Check if stock was added to portfolio
                if test_stock['symbol'] in updated_portfolio['stocks']:
                    print(f"✅ Stock added to portfolio: {updated_portfolio['stocks'][test_stock['symbol']]} shares")
                    self.tests_passed += 1
                else:
                    print(f"❌ Stock not found in portfolio")
                
                self.tests_run += 1
        
        # Test insufficient funds
        expensive_trade = {
            "symbol": test_stock['symbol'],
            "action": "buy",
            "quantity": 1000000  # Very large quantity
        }
        
        success, _ = self.run_test(
            "Buy with Insufficient Funds", 
            "POST", 
            "portfolio/trade", 
            400,  # Should return 400 error
            data=expensive_trade
        )

    def test_data_refresh(self):
        """Test stock data refresh endpoint"""
        print("\n" + "=" * 60)
        print("TESTING DATA REFRESH")
        print("=" * 60)
        
        success, _ = self.run_test(
            "Trigger Stock Update", 
            "POST", 
            "stocks/update", 
            200
        )

    def run_all_tests(self):
        """Run all tests"""
        print("🚀 Starting Stock Trading Assistant API Tests")
        print(f"🌐 Testing against: {self.base_url}")
        
        self.test_basic_endpoints()
        self.test_trading_functionality()
        self.test_data_refresh()
        
        # Print final results
        print("\n" + "=" * 60)
        print("TEST RESULTS SUMMARY")
        print("=" * 60)
        print(f"📊 Tests Run: {self.tests_run}")
        print(f"✅ Tests Passed: {self.tests_passed}")
        print(f"❌ Tests Failed: {self.tests_run - self.tests_passed}")
        print(f"📈 Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("\n🎉 All tests passed! API is working correctly.")
            return 0
        else:
            print(f"\n⚠️  {self.tests_run - self.tests_passed} test(s) failed. Please check the issues above.")
            return 1

def main():
    tester = StockTradingAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())