
"""
Kotak Neo Live Trading CLI – OCO (One-Cancels-Other)

Overview
--------
This script implements a Python-based command-line trading tool that
interacts with the Kotak Neo API to manage live trades.

Key design goals:
- Non-blocking execution so the CLI remains responsive at all times
- Live LTP tracking for symbols with in-place terminal updates
- Background trade management with One-Cancels-Other (OCO) logic
- Clean separation between user input, price streaming, and order handling

Concurrency Model
-----------------
- Python threading is used for concurrency
- Each symbol gets its own LTP streaming thread
- Each trade is managed in an independent background thread
- The main thread is reserved only for user interaction

This structure closely mirrors how real trading terminals handle
simultaneous price updates and order lifecycle management.
"""

import threading
import time
import sys
import uuid
from datetime import datetime
from typing import Dict
import os

def clear_screen():
    """Clear the terminal screen (cross-platform)."""
    os.system('cls' if os.name == 'nt' else 'clear')

try:
    from mock_neo_api import MockNeoAPI
    neo_api = MockNeoAPI()
    print("Using mock API for testing.")
except ImportError:
    # Example for real usage:
    # from kotakneo import NeoAPI
    # neo_api = NeoAPI(...)
    # neo_api.login(...)
    print("Warning: No API configured.")
    neo_api = None

# GLOBAL STATE & THREAD SAFETY
print_lock = threading.Lock()
trades_lock = threading.Lock()

trades_registry: Dict[str, dict] = {}

# Basic performance metrics
total_trades = 0
winning_trades = 0
total_pnl = 0.0

# THREAD-SAFE UTILITIES
def safe_print(message: str, end: str = "\n"):
    """Thread-safe console output."""
    with print_lock:
        sys.stdout.write(message + end)
        sys.stdout.flush()

def log_trade_event(trade_id: str, event: str):
    """Log trade-related events with timestamps."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    safe_print(f"[{timestamp}] Trade {trade_id}: {event}")

def register_trade(trade_id: str, symbol: str, side: str, qty: int):
    """Register a new trade in the global trade registry."""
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

def update_trade_status(trade_id: str, status: str, **updates):
    """Safely update the status and details of a trade."""
    with trades_lock:
        if trade_id in trades_registry:
            trades_registry[trade_id]["status"] = status
            trades_registry[trade_id].update(updates)

# LIVE LTP STREAMER
def stream_ltp(symbol: str, stop_event: threading.Event):
    """
    Continuously fetch and display the latest LTP for a symbol.
    The price is refreshed in-place on a single terminal line.
    """
    try:
        while not stop_event.is_set():
            ltp = neo_api.get_ltp(symbol)
            with print_lock:
                sys.stdout.write(
                    f"\r{symbol} | Current LTP: ₹{ltp:,.2f}   "
                )
                sys.stdout.flush()
            time.sleep(0.5)
    finally:
        # Clear the line when stopping the stream
        with print_lock:
            sys.stdout.write("\r" + " " * 80 + "\r")
            sys.stdout.flush()

# OCO TRADE MANAGER
def manage_trade_oco(
    trade_id: str,
    symbol: str,
    side: str,
    qty: int,
    sl_points: float,
    tgt_points: float
):
    """
    Execute a market order and manage stop-loss and target orders
    using One-Cancels-Other logic.

    This function runs entirely in the background and does not
    block the main CLI loop.
    """
    global total_trades, winning_trades, total_pnl

    try:
        log_trade_event(trade_id, "Placing market order")

        entry_order = neo_api.place_order(
            symbol=symbol,
            side=side,
            quantity=qty,
            order_type="MARKET"
        )

        entry_price = entry_order["avg_price"]
        update_trade_status(trade_id, "ENTERED", entry_price=entry_price)

        # Calculate exit prices
        if side == "B":
            sl_price = entry_price - sl_points
            tgt_price = entry_price + tgt_points
            exit_side = "S"
        else:
            sl_price = entry_price + sl_points
            tgt_price = entry_price - tgt_points
            exit_side = "B"

        # Place SL and Target orders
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

        update_trade_status(
            trade_id,
            "MONITORING",
            sl_id=sl_id,
            tgt_id=tgt_id
        )

        # Monitor orders until one completes
        while True:
            sl_status = neo_api.get_order_status(sl_id)
            tgt_status = neo_api.get_order_status(tgt_id)

            if sl_status == "COMPLETE":
                neo_api.cancel_order(tgt_id)
                pnl = (-sl_points if side == "B" else sl_points) * qty
                break

            if tgt_status == "COMPLETE":
                neo_api.cancel_order(sl_id)
                pnl = (tgt_points if side == "B" else -tgt_points) * qty
                winning_trades += 1
                break

            time.sleep(0.5)

        total_trades += 1
        total_pnl += pnl

        update_trade_status(
            trade_id,
            "CLOSED",
            exit_price=sl_price if sl_status == "COMPLETE" else tgt_price,
            pnl=pnl
        )

    except Exception as e:
        update_trade_status(trade_id, "ERROR", error=str(e))
        safe_print(f"Trade {trade_id} failed: {e}")

# MAIN CLI LOOP
def main():
    """Main non-blocking CLI event loop."""
    clear_screen()
    safe_print("Kotak Neo Live Trading CLI")
    safe_print("OCO-enabled, non-blocking execution\n")

    if neo_api is None:
        safe_print("API not configured. Exiting.")
        return

    while True:
        symbol = input("Which symbol to enter? (or 'exit'): ").strip().upper()
        if symbol == "EXIT":
            break
        if not symbol:
            continue

        stop_event = threading.Event()
        ltp_thread = threading.Thread(
            target=stream_ltp,
            args=(symbol, stop_event),
            daemon=True
        )
        ltp_thread.start()

        side = input("\nBuy or Sell (B/S): ").strip().upper()
        qty = int(input("Quantity: "))
        sl_points = float(input("Stop-loss points: "))
        tgt_points = float(input("Target points: "))

        stop_event.set()

        trade_id = str(uuid.uuid4())[:8]
        register_trade(trade_id, symbol, side, qty)

        threading.Thread(
            target=manage_trade_oco,
            args=(trade_id, symbol, side, qty, sl_points, tgt_points),
            daemon=True
        ).start()

        safe_print(f"Trade {trade_id} submitted.\n")
if __name__ == "__main__":
    main()
