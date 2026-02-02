#!/usr/bin/env python3
"""
Kotak Neo Live Trading CLI - OCO (One-Cancels-Other) Implementation
====================================================================

Architecture:
- Threading-based concurrency for non-blocking execution
- Dedicated LTP streamer thread per symbol (single-line refresh)
- Background trade manager threads for OCO logic
- Thread-safe state management with locks
- Main thread never blocks → immediately accepts new trades

Author: [Your Name]
Date: February 2026
"""

import threading
import time
import sys
import uuid
from datetime import datetime
from typing import Dict, Optional
from collections import defaultdict
import os

# Clear screen helper
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

# MOCK API - Replace with actual Kotak Neo SDK
try:
    from mock_neo_api import MockNeoAPI
    neo_api = MockNeoAPI()
    print("✅ Using Mock API (for testing)")
except ImportError:
    # Uncomment below when using real API
    # from kotakneo import NeoAPI
    # neo_api = NeoAPI(...)
    # neo_api.login(...)
    print("⚠️ Warning: No API configured")
    neo_api = None

# GLOBAL STATE & THREAD SAFETY
print_lock = threading.Lock()
trades_registry: Dict[str, dict] = {}
trades_lock = threading.Lock()

# Performance metrics
total_trades = 0
winning_trades = 0
total_pnl = 0.0

# THREAD-SAFE UTILITIES
def safe_print(msg: str, end="\n"):
    """Thread-safe console output"""
    with print_lock:
        sys.stdout.write(msg + end)
        sys.stdout.flush()

def log_trade_event(trade_id: str, event: str):
    """Log trade events with timestamp"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    safe_print(f"[{timestamp}] Trade {trade_id}: {event}")

def update_trade_status(trade_id: str, status: str, **kwargs):
    """Update trade registry with thread safety"""
    with trades_lock:
        if trade_id in trades_registry:
            trades_registry[trade_id]["status"] = status
            trades_registry[trade_id].update(kwargs)

def register_trade(trade_id: str, symbol: str, side: str, qty: int):
    """Register new trade in global registry"""
    with trades_lock:
        trades_registry[trade_id] = {
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "status": "PENDING",
            "entry_price": None,
            "exit_price": None,
            "pnl": 0.0,
            "start_time": datetime.now()
        }

# LIVE LTP STREAMER (Single Line Update)
def stream_ltp(symbol: str, stop_event: threading.Event):
    """
    Continuously updates LTP on a single terminal line
    Non-blocking, runs in dedicated thread per symbol
    """
    try:
        while not stop_event.is_set():
            try:
                # Fetch live LTP from API
                ltp = neo_api.get_ltp(symbol)
                
                # Overwrite same line with \r (carriage return)
                with print_lock:
                    sys.stdout.write(f"\r📈 {symbol} | Current LTP: ₹{ltp:,.2f}   ")
                    sys.stdout.flush()
                
                time.sleep(0.5)  # 2Hz refresh rate
            
            except Exception as e:
                safe_print(f"\n[LTP ERROR] {symbol}: {e}")
                break
    
    finally:
        # Clean up line on exit
        with print_lock:
            sys.stdout.write("\r" + " " * 80 + "\r")
            sys.stdout.flush()

# OCO TRADE MANAGER (Core Logic)
def manage_trade_oco(
    trade_id: str,
    symbol: str,
    side: str,
    qty: int,
    sl_points: float,
    tgt_points: float
):
    """
    Executes market order and manages SL & Target orders (OCO)
    Implements One-Cancels-Other logic
    Runs in background thread per trade
    """
    global total_trades, winning_trades, total_pnl
    
    try:
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # STEP 1: EXECUTE MARKET ORDER
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        log_trade_event(trade_id, f"Placing MARKET {side} order for {qty} {symbol}")
        
        entry_order = neo_api.place_order(
            symbol=symbol,
            side=side,
            quantity=qty,
            order_type="MARKET"
        )
        
        entry_price = entry_order["avg_price"]
        update_trade_status(trade_id, "ENTERED", entry_price=entry_price)
        
        safe_print(f"\n{'='*60}")
        safe_print(f"✅ Trade {trade_id} ENTERED @ ₹{entry_price:,.2f}")
        safe_print(f"   Symbol: {symbol} | Side: {side} | Qty: {qty}")
        safe_print(f"{'='*60}\n")
        
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # STEP 2: CALCULATE SL & TARGET PRICES
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        if side == "B":  # Long position
            sl_price = entry_price - sl_points
            tgt_price = entry_price + tgt_points
            exit_side = "S"
        else:  # Short position
            sl_price = entry_price + sl_points
            tgt_price = entry_price - tgt_points
            exit_side = "B"
        
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # STEP 3: PLACE SL & TARGET ORDERS
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        sl_order = neo_api.place_order(
            symbol=symbol,
            side=exit_side,
            quantity=qty,
            order_type="SL",
            price=sl_price
        )
        
        tgt_order = neo_api.place_order(
            symbol=symbol,
            side=exit_side,
            quantity=qty,
            order_type="LIMIT",
            price=tgt_price
        )
        
        sl_id = sl_order["order_id"]
        tgt_id = tgt_order["order_id"]
        
        safe_print(f"🛡️  SL Order Placed @ ₹{sl_price:,.2f} (ID: {sl_id})")
        safe_print(f"🎯 Target Order Placed @ ₹{tgt_price:,.2f} (ID: {tgt_id})\n")
        
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # STEP 4: MONITOR ORDERS (OCO LOGIC)
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        update_trade_status(trade_id, "MONITORING", sl_id=sl_id, tgt_id=tgt_id)
        
        while True:
            # Poll order statuses
            sl_status = neo_api.get_order_status(sl_id)
            tgt_status = neo_api.get_order_status(tgt_id)
            
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            # CASE 1: STOP-LOSS HIT
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            if sl_status == "COMPLETE":
                neo_api.cancel_order(tgt_id)
                
                pnl = -sl_points * qty if side == "B" else sl_points * qty
                total_pnl += pnl
                total_trades += 1
                
                update_trade_status(
                    trade_id,
                    "CLOSED_SL",
                    exit_price=sl_price,
                    pnl=pnl
                )
                
                safe_print(f"\n{'='*60}")
                safe_print(f"❌ STOP-LOSS HIT | Trade {trade_id}")
                safe_print(f"   Exit Price: ₹{sl_price:,.2f}")
                safe_print(f"   P&L: ₹{pnl:,.2f}")
                safe_print(f"   Target Order {tgt_id} CANCELLED")
                safe_print(f"{'='*60}\n")
                break
            
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            # CASE 2: TARGET HIT
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            if tgt_status == "COMPLETE":
                neo_api.cancel_order(sl_id)
                
                pnl = tgt_points * qty if side == "B" else -tgt_points * qty
                total_pnl += pnl
                total_trades += 1
                winning_trades += 1
                
                update_trade_status(
                    trade_id,
                    "CLOSED_TARGET",
                    exit_price=tgt_price,
                    pnl=pnl
                )
                
                safe_print(f"\n{'='*60}")
                safe_print(f"🎉 TARGET HIT | Trade {trade_id}")
                safe_print(f"   Exit Price: ₹{tgt_price:,.2f}")
                safe_print(f"   P&L: ₹{pnl:,.2f}")
                safe_print(f"   SL Order {sl_id} CANCELLED")
                safe_print(f"{'='*60}\n")
                break
            
            # Poll every 500ms
            time.sleep(0.5)
    
    except Exception as e:
        safe_print(f"\n❌ [TRADE ERROR] {trade_id}: {str(e)}\n")
        update_trade_status(trade_id, "ERROR", error=str(e))

# STATISTICS DISPLAY
def show_statistics():
    """Display trading statistics"""
    safe_print(f"\n{'='*60}")
    safe_print(f"📊 TRADING STATISTICS")
    safe_print(f"{'='*60}")
    safe_print(f"Total Trades: {total_trades}")
    safe_print(f"Winning Trades: {winning_trades}")
    safe_print(f"Win Rate: {(winning_trades/total_trades*100) if total_trades > 0 else 0:.1f}%")
    safe_print(f"Total P&L: ₹{total_pnl:,.2f}")
    safe_print(f"Active Trades: {len([t for t in trades_registry.values() if t['status'] in ['PENDING', 'ENTERED', 'MONITORING']])}")
    safe_print(f"{'='*60}\n")

# MAIN CLI LOOP
def main():
    """Main event loop - non-blocking CLI interface"""
    
    clear_screen()
    safe_print("\n" + "="*60)
    safe_print("🚀 KOTAK NEO LIVE TRADING CLI")
    safe_print("="*60)
    safe_print("✅ OCO (One-Cancels-Other) Enabled")
    safe_print("✅ Non-Blocking Concurrent Execution")
    safe_print("✅ Live LTP Streaming")
    safe_print("="*60 + "\n")
    
    if neo_api is None:
        safe_print("❌ ERROR: API not configured. Please check mock_neo_api.py\n")
        return
    
    while True:
        try:
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            # STEP 1: SYMBOL SELECTION & LTP STREAMING
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            symbol = input("\n🔍 Which symbol to enter? (or 'stats'/'exit'): ").strip().upper()
            
            if symbol == "EXIT":
                safe_print("\n👋 Exiting... Active trades will continue in background.\n")
                # In production, wait for threads or save state
                break
            
            if symbol == "STATS":
                show_statistics()
                continue
            
            if not symbol:
                continue
            
            # Start live LTP display
            stop_event = threading.Event()
            ltp_thread = threading.Thread(
                target=stream_ltp,
                args=(symbol, stop_event),
                daemon=True
            )
            ltp_thread.start()
            
            # Let LTP display for a moment
            time.sleep(2)
            
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            # STEP 2: COLLECT TRADE PARAMETERS
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            print()  # New line after LTP
            side = input("📊 B/S? (Buy/Sell): ").strip().upper()
            
            if side not in ["B", "S"]:
                safe_print("❌ Invalid side. Use 'B' or 'S'\n")
                stop_event.set()
                continue
            
            try:
                qty = int(input("🔢 Quantity?: "))
                sl_points = float(input("🛡️  SL points?: "))
                tgt_points = float(input("🎯 Target points?: "))
            except ValueError:
                safe_print("❌ Invalid input. Please enter valid numbers.\n")
                stop_event.set()
                continue
            
            # Stop LTP display to clean up terminal
            stop_event.set()
            time.sleep(0.1)
            print()  # Clean line
            
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            # STEP 3: FIRE TRADE IN BACKGROUND (NON-BLOCKING)
            # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            trade_id = str(uuid.uuid4())[:8]
            register_trade(trade_id, symbol, side, qty)
            
            # Launch trade manager thread
            trade_thread = threading.Thread(
                target=manage_trade_oco,
                args=(trade_id, symbol, side, qty, sl_points, tgt_points),
                daemon=True
            )
            trade_thread.start()
            
            safe_print(f"✅ Trade {trade_id} submitted to background\n")
            safe_print("🔁 Ready for next trade...\n")
        
        except KeyboardInterrupt:
            safe_print("\n\n⚠️  Ctrl+C detected. Type 'exit' to quit gracefully.\n")
            continue
        except Exception as e:
            safe_print(f"\n❌ Unexpected error: {e}\n")

# ENTRY POINT
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        safe_print("\n\n👋 Goodbye!\n")
