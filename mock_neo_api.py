"""
Mock Kotak Neo API for Testing
================================

This module simulates the Kotak Neo API behavior for testing purposes.
Replace this with actual kotakneo SDK imports when ready for production.

Features:
- Realistic price movements
- Simulated order execution delays
- Order status tracking
- Random fill scenarios
"""

import random
import time
import uuid
from typing import Dict, Optional


class MockNeoAPI:
    """
    Mock implementation of Kotak Neo API
    Simulates realistic trading behavior for testing
    """
    
    def __init__(self):
        """Initialize mock API with price data"""
        self.base_prices = {
            "RELIANCE": 2500.00,
            "INFY": 1450.00,
            "TCS": 3200.00,
            "HDFCBANK": 1600.00,
            "ICICIBANK": 950.00,
            "SBIN": 575.00,
            "TATASTEEL": 125.00,
            "WIPRO": 410.00,
            "LT": 3150.00,
            "AXISBANK": 1050.00,
            "NIFTY": 21500.00,
            "BANKNIFTY": 45000.00
        }
        
        self.orders: Dict[str, dict] = {}
        self.order_fills: Dict[str, str] = {}  # order_id -> status
        self.logged_in = True
        
        # Price volatility (standard deviation as % of price)
        self.volatility = 0.001  # 0.1% per tick
    
    def get_ltp(self, symbol: str) -> float:
        """
        Get Last Traded Price for a symbol
        Simulates live price movements
        
        Args:
            symbol: Trading symbol (e.g., "RELIANCE")
        
        Returns:
            Current LTP with simulated volatility
        """
        if symbol not in self.base_prices:
            # If unknown symbol, initialize with random price
            self.base_prices[symbol] = random.uniform(100, 5000)
        
        base = self.base_prices[symbol]
        
        # Simulate random walk
        change_pct = random.gauss(0, self.volatility)
        new_price = base * (1 + change_pct)
        
        # Update base for next call (trending behavior)
        self.base_prices[symbol] = new_price
        
        return round(new_price, 2)
    
    def place_order(
        self,
        symbol: str,
        side: str,
        quantity: int,
        order_type: str,
        price: Optional[float] = None
    ) -> dict:
        """
        Place an order
        
        Args:
            symbol: Trading symbol
            side: "B" (Buy) or "S" (Sell)
            quantity: Number of shares
            order_type: "MARKET", "LIMIT", or "SL"
            price: Limit/SL price (optional for MARKET orders)
        
        Returns:
            Order confirmation dict with order_id and avg_price
        """
        order_id = str(uuid.uuid4())
        
        # Simulate network delay
        time.sleep(random.uniform(0.1, 0.3))
        
        # For market orders, use current LTP
        if order_type == "MARKET":
            avg_price = self.get_ltp(symbol)
            status = "COMPLETE"
        else:
            avg_price = price if price else self.get_ltp(symbol)
            status = "PENDING"
        
        # Store order details
        self.orders[order_id] = {
            "order_id": order_id,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "order_type": order_type,
            "price": price,
            "avg_price": avg_price,
            "status": status,
            "timestamp": time.time()
        }
        
        self.order_fills[order_id] = status
        
        # For limit/SL orders, simulate eventual fill in background
        if order_type in ["LIMIT", "SL"]:
            self._simulate_order_fill(order_id, symbol, price, order_type)
        
        return {
            "order_id": order_id,
            "avg_price": avg_price,
            "status": status
        }
    
    def _simulate_order_fill(self, order_id: str, symbol: str, target_price: float, order_type: str):
        """
        Background simulation of limit/SL order fills
        This would be event-driven in real API
        """
        import threading
        
        def fill_order():
            # Random time to fill (5-30 seconds)
            wait_time = random.uniform(5, 30)
            time.sleep(wait_time)
            
            # 80% chance of fill, 20% chance order remains pending
            if random.random() < 0.8:
                self.order_fills[order_id] = "COMPLETE"
                self.orders[order_id]["status"] = "COMPLETE"
            
        # Run in daemon thread
        thread = threading.Thread(target=fill_order, daemon=True)
        thread.start()
    
    def get_order_status(self, order_id: str) -> str:
        """
        Get current status of an order
        
        Args:
            order_id: Unique order identifier
        
        Returns:
            Order status: "PENDING", "COMPLETE", "CANCELLED", "REJECTED"
        """
        # Simulate API latency
        time.sleep(random.uniform(0.05, 0.15))
        
        return self.order_fills.get(order_id, "PENDING")
    
    def cancel_order(self, order_id: str) -> dict:
        """
        Cancel a pending order
        
        Args:
            order_id: Unique order identifier
        
        Returns:
            Cancellation confirmation
        """
        time.sleep(random.uniform(0.1, 0.2))
        
        if order_id in self.order_fills:
            current_status = self.order_fills[order_id]
            
            if current_status == "PENDING":
                self.order_fills[order_id] = "CANCELLED"
                self.orders[order_id]["status"] = "CANCELLED"
                return {"status": "SUCCESS", "message": "Order cancelled"}
            else:
                return {"status": "FAILED", "message": f"Order already {current_status}"}
        
        return {"status": "FAILED", "message": "Order not found"}
    
    def get_order_history(self, symbol: Optional[str] = None) -> list:
        """
        Get order history
        
        Args:
            symbol: Filter by symbol (optional)
        
        Returns:
            List of order dicts
        """
        if symbol:
            return [o for o in self.orders.values() if o["symbol"] == symbol]
        
        return list(self.orders.values())
    
    def get_positions(self) -> list:
        """
        Get current positions
        
        Returns:
            List of position dicts
        """
        # Simplified - just return executed orders
        positions = {}
        
        for order in self.orders.values():
            if order["status"] == "COMPLETE":
                symbol = order["symbol"]
                qty = order["quantity"] * (1 if order["side"] == "B" else -1)
                
                if symbol in positions:
                    positions[symbol]["quantity"] += qty
                else:
                    positions[symbol] = {
                        "symbol": symbol,
                        "quantity": qty,
                        "avg_price": order["avg_price"]
                    }
        
        return [p for p in positions.values() if p["quantity"] != 0]
    
    def __repr__(self):
        return f"<MockNeoAPI: {len(self.orders)} orders, {len(self.base_prices)} symbols tracked>"


# EXAMPLE USAGE
if __name__ == "__main__":
    # Quick test
    api = MockNeoAPI()
    
    print("Testing Mock API...")
    print(f"\n1. Get LTP for RELIANCE: ₹{api.get_ltp('RELIANCE'):,.2f}")
    
    print("\n2. Place MARKET BUY order")
    order = api.place_order("RELIANCE", "B", 10, "MARKET")
    print(f"   Order ID: {order['order_id']}")
    print(f"   Fill Price: ₹{order['avg_price']:,.2f}")
    
    print("\n3. Place LIMIT SELL order")
    limit_order = api.place_order("RELIANCE", "S", 10, "LIMIT", price=2600.00)
    print(f"   Order ID: {limit_order['order_id']}")
    print(f"   Status: {api.get_order_status(limit_order['order_id'])}")
    
    print("\n4. Cancel order")
    result = api.cancel_order(limit_order['order_id'])
    print(f"   Result: {result}")
    
    print("\n✅ Mock API working correctly")
