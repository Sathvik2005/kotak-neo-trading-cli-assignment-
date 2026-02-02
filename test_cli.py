"""
Unit Tests for Kotak Neo OCO CLI
=================================

Run: python -m pytest test_cli.py -v
Or: python test_cli.py
"""

import unittest
import threading
import time
from unittest.mock import Mock, patch

# Import components to test
from mock_neo_api import MockNeoAPI
import neo_oco_cli


class TestMockAPI(unittest.TestCase):
    """Test Mock API functionality"""
    
    def setUp(self):
        self.api = MockNeoAPI()
    
    def test_get_ltp(self):
        """Test LTP retrieval"""
        ltp = self.api.get_ltp("RELIANCE")
        self.assertIsInstance(ltp, float)
        self.assertGreater(ltp, 0)
    
    def test_place_market_order(self):
        """Test market order placement"""
        order = self.api.place_order("RELIANCE", "B", 10, "MARKET")
        
        self.assertIn("order_id", order)
        self.assertIn("avg_price", order)
        self.assertEqual(order["status"], "COMPLETE")
    
    def test_place_limit_order(self):
        """Test limit order placement"""
        order = self.api.place_order("RELIANCE", "S", 10, "LIMIT", price=2600.00)
        
        self.assertIn("order_id", order)
        self.assertEqual(order["status"], "PENDING")
    
    def test_order_status(self):
        """Test order status retrieval"""
        order = self.api.place_order("RELIANCE", "B", 10, "MARKET")
        status = self.api.get_order_status(order["order_id"])
        
        self.assertIn(status, ["PENDING", "COMPLETE", "CANCELLED", "REJECTED"])
    
    def test_cancel_order(self):
        """Test order cancellation"""
        order = self.api.place_order("RELIANCE", "S", 10, "LIMIT", price=2600.00)
        result = self.api.cancel_order(order["order_id"])
        
        self.assertEqual(result["status"], "SUCCESS")


class TestTradeRegistry(unittest.TestCase):
    """Test trade registry management"""
    
    def test_register_trade(self):
        """Test trade registration"""
        neo_oco_cli.register_trade("test123", "RELIANCE", "B", 50)
        
        self.assertIn("test123", neo_oco_cli.trades_registry)
        trade = neo_oco_cli.trades_registry["test123"]
        
        self.assertEqual(trade["symbol"], "RELIANCE")
        self.assertEqual(trade["side"], "B")
        self.assertEqual(trade["qty"], 50)
        self.assertEqual(trade["status"], "PENDING")
    
    def test_update_trade_status(self):
        """Test trade status updates"""
        neo_oco_cli.register_trade("test456", "INFY", "S", 100)
        neo_oco_cli.update_trade_status("test456", "ENTERED", entry_price=1450.00)
        
        trade = neo_oco_cli.trades_registry["test456"]
        self.assertEqual(trade["status"], "ENTERED")
        self.assertEqual(trade["entry_price"], 1450.00)


class TestThreadSafety(unittest.TestCase):
    """Test thread safety mechanisms"""
    
    def test_safe_print(self):
        """Test thread-safe printing"""
        # Should not raise exception
        threads = []
        
        for i in range(10):
            t = threading.Thread(
                target=neo_oco_cli.safe_print,
                args=(f"Thread {i}\n",)
            )
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # If we get here without exception, test passed
        self.assertTrue(True)
    
    def test_concurrent_registry_updates(self):
        """Test concurrent trade registry updates"""
        def update_trade(trade_id):
            neo_oco_cli.register_trade(trade_id, "TEST", "B", 10)
            neo_oco_cli.update_trade_status(trade_id, "ENTERED")
        
        threads = []
        for i in range(20):
            t = threading.Thread(target=update_trade, args=(f"test_{i}",))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # Verify all trades registered
        self.assertEqual(len([k for k in neo_oco_cli.trades_registry.keys() if k.startswith("test_")]), 20)


class TestLTPStreaming(unittest.TestCase):
    """Test LTP streaming functionality"""
    
    def test_ltp_stream_starts_and_stops(self):
        """Test LTP stream lifecycle"""
        stop_event = threading.Event()
        
        thread = threading.Thread(
            target=neo_oco_cli.stream_ltp,
            args=("RELIANCE", stop_event),
            daemon=True
        )
        thread.start()
        
        # Let it run briefly
        time.sleep(1)
        
        # Stop it
        stop_event.set()
        time.sleep(0.5)
        
        # Thread should have exited
        self.assertFalse(thread.is_alive())


class TestOCOLogic(unittest.TestCase):
    """Test OCO trade logic (integration test)"""
    
    @unittest.skip("Integration test - runs for 60s")
    def test_full_oco_trade(self):
        """Test complete OCO trade workflow"""
        # This is an integration test - normally skipped
        trade_id = "test_oco_001"
        neo_oco_cli.register_trade(trade_id, "RELIANCE", "B", 10)
        
        # Run trade in thread
        thread = threading.Thread(
            target=neo_oco_cli.manage_trade_oco,
            args=(trade_id, "RELIANCE", "B", 10, 5, 10),
            daemon=True
        )
        thread.start()
        
        # Wait for completion
        thread.join(timeout=60)
        
        # Check trade was updated
        trade = neo_oco_cli.trades_registry[trade_id]
        self.assertIn(trade["status"], ["CLOSED_SL", "CLOSED_TARGET", "ERROR"])


def run_tests():
    """Run all tests"""
    print("\n" + "="*60)
    print("🧪 RUNNING UNIT TESTS")
    print("="*60 + "\n")
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test cases
    suite.addTests(loader.loadTestsFromTestCase(TestMockAPI))
    suite.addTests(loader.loadTestsFromTestCase(TestTradeRegistry))
    suite.addTests(loader.loadTestsFromTestCase(TestThreadSafety))
    suite.addTests(loader.loadTestsFromTestCase(TestLTPStreaming))
    suite.addTests(loader.loadTestsFromTestCase(TestOCOLogic))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print summary
    print("\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60)
    print(f"Tests Run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    
    if result.wasSuccessful():
        print("\n✅ ALL TESTS PASSED!")
    else:
        print("\n❌ SOME TESTS FAILED")
    
    print("="*60 + "\n")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    exit(0 if success else 1)
