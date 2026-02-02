"""
Quick Demo Script - Test OCO CLI Without Manual Input
======================================================

This script demonstrates the CLI functionality programmatically.
Use this to show the interviewer how it works!

Run: python demo.py
"""

import sys
import time
import threading
from io import StringIO
from unittest.mock import patch

# Import main CLI components
from neo_oco_cli import (
    stream_ltp,
    manage_trade_oco,
    safe_print,
    register_trade,
    neo_api
)


def demo_ltp_streaming():
    """Demo 1: Live LTP Display"""
    print("\n" + "="*60)
    print("DEMO 1: Live LTP Streaming (Single Line Refresh)")
    print("="*60)
    
    stop_event = threading.Event()
    
    # Start LTP stream
    ltp_thread = threading.Thread(
        target=stream_ltp,
        args=("RELIANCE", stop_event),
        daemon=True
    )
    ltp_thread.start()
    
    # Let it run for 5 seconds
    print("Watching RELIANCE for 5 seconds...")
    time.sleep(5)
    
    # Stop stream
    stop_event.set()
    time.sleep(0.5)
    
    print("\n✅ LTP streaming demo complete\n")


def demo_oco_trade():
    """Demo 2: OCO Trade Execution"""
    print("\n" + "="*60)
    print("DEMO 2: OCO Trade Execution (Non-Blocking)")
    print("="*60)
    
    # Trade parameters
    trades = [
        ("RELIANCE", "B", 50, 10, 20),
        ("INFY", "S", 100, 15, 30),
        ("TCS", "B", 75, 12, 25)
    ]
    
    print(f"\nSubmitting {len(trades)} trades concurrently...")
    
    threads = []
    
    for symbol, side, qty, sl, tgt in trades:
        trade_id = f"demo_{symbol}"
        register_trade(trade_id, symbol, side, qty)
        
        # Start trade in background
        t = threading.Thread(
            target=manage_trade_oco,
            args=(trade_id, symbol, side, qty, sl, tgt),
            daemon=True
        )
        t.start()
        threads.append(t)
        
        print(f"  ✅ Submitted {trade_id}")
        time.sleep(0.5)  # Stagger submissions
    
    print(f"\n✅ All {len(trades)} trades running in background")
    print("⏳ Waiting for trades to execute (max 60s)...")
    
    # Wait for all trades (with timeout)
    start = time.time()
    for t in threads:
        remaining = max(0, 60 - (time.time() - start))
        t.join(timeout=remaining)
    
    print("\n✅ All trades completed or timed out\n")


def demo_concurrent_entry():
    """Demo 3: Non-Blocking Behavior"""
    print("\n" + "="*60)
    print("DEMO 3: Demonstrating Non-Blocking CLI")
    print("="*60)
    
    print("\nSimulating rapid trade entries...")
    print("(This shows main thread never blocks)\n")
    
    symbols = ["RELIANCE", "INFY", "TCS", "HDFCBANK", "ICICIBANK"]
    
    for i, symbol in enumerate(symbols):
        trade_id = f"rapid_{i+1}"
        register_trade(trade_id, symbol, "B", 10)
        
        # Simulate instant submission (no blocking)
        threading.Thread(
            target=manage_trade_oco,
            args=(trade_id, symbol, "B", 10, 5, 10),
            daemon=True
        ).start()
        
        print(f"  [{i+1}] Trade {trade_id} submitted → Main thread ready immediately")
        time.sleep(0.2)  # Tiny delay to show sequence
    
    print(f"\n✅ Submitted {len(symbols)} trades in rapid succession")
    print("✅ Main thread was NEVER blocked\n")
    
    time.sleep(2)


def demo_statistics():
    """Demo 4: Show Statistics"""
    print("\n" + "="*60)
    print("DEMO 4: Trading Statistics")
    print("="*60)
    
    from neo_oco_cli import show_statistics
    show_statistics()


def main():
    """Run all demos"""
    print("\n" + "="*70)
    print("🎬 KOTAK NEO OCO CLI - INTERACTIVE DEMO")
    print("="*70)
    print("\nThis demo showcases all key features without manual input")
    print("Perfect for showing interviewers! 🚀\n")
    
    if neo_api is None:
        print("❌ Mock API not available. Check mock_neo_api.py")
        return
    
    try:
        # Run demos
        demo_ltp_streaming()
        time.sleep(1)
        
        demo_oco_trade()
        time.sleep(1)
        
        demo_concurrent_entry()
        time.sleep(1)
        
        demo_statistics()
        
        print("\n" + "="*70)
        print("🎉 DEMO COMPLETE!")
        print("="*70)
        print("\n💡 Key Takeaways:")
        print("   ✅ Live LTP updates on single line")
        print("   ✅ OCO logic (one-cancels-other)")
        print("   ✅ Non-blocking concurrent execution")
        print("   ✅ Thread-safe state management")
        print("   ✅ Statistics tracking\n")
        
        print("📝 To run interactive CLI: python neo_oco_cli.py\n")
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Demo interrupted by user\n")
    except Exception as e:
        print(f"\n❌ Error during demo: {e}\n")


if __name__ == "__main__":
    main()
