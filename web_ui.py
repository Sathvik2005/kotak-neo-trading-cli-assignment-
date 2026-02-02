#!/usr/bin/env python3
"""
Kotak Neo OCO Trading CLI - Web UI
===================================

Production-ready web interface with real-time LTP streaming,
live trade monitoring, and OCO order management.

Features:
- Real-time LTP updates via Server-Sent Events (SSE)
- Live trade dashboard
- Non-blocking concurrent trade execution
- OCO logic visualization
- Statistics and P&L tracking

Run: python web_ui.py
Then open: http://localhost:5000

Author: Trading Systems Team
Date: February 2026
"""

from flask import Flask, render_template, request, jsonify, Response
import threading
import time
import uuid
import json
from datetime import datetime
from collections import defaultdict
import queue

# Import the trading logic from our CLI
try:
    from mock_neo_api import MockNeoAPI
    neo_api = MockNeoAPI()
except ImportError:
    print("⚠️ Warning: Mock API not available")
    neo_api = None

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GLOBAL STATE MANAGEMENT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

app = Flask(__name__)
trades_registry = {}
trades_lock = threading.Lock()
ltp_streams = {}  # symbol -> queue of SSE clients
ltp_lock = threading.Lock()

# Statistics
total_trades = 0
winning_trades = 0
total_pnl = 0.0
stats_lock = threading.Lock()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HELPER FUNCTIONS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def register_trade(trade_id, symbol, side, qty):
    """Register new trade in global registry"""
    with trades_lock:
        trades_registry[trade_id] = {
            "trade_id": trade_id,
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "status": "PENDING",
            "entry_price": None,
            "sl_price": None,
            "target_price": None,
            "exit_price": None,
            "pnl": 0.0,
            "start_time": datetime.now().isoformat(),
            "messages": []
        }

def update_trade_status(trade_id, status, **kwargs):
    """Update trade status with thread safety"""
    with trades_lock:
        if trade_id in trades_registry:
            trades_registry[trade_id]["status"] = status
            trades_registry[trade_id].update(kwargs)

def add_trade_message(trade_id, message):
    """Add timestamped message to trade"""
    with trades_lock:
        if trade_id in trades_registry:
            timestamp = datetime.now().strftime("%H:%M:%S")
            trades_registry[trade_id]["messages"].append({
                "time": timestamp,
                "message": message
            })

def update_statistics(pnl, is_win):
    """Update global trading statistics"""
    global total_trades, winning_trades, total_pnl
    with stats_lock:
        total_trades += 1
        if is_win:
            winning_trades += 1
        total_pnl += pnl

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# LTP STREAMING (Server-Sent Events)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def stream_ltp_background(symbol):
    """Background thread for streaming LTP to connected clients"""
    while True:
        with ltp_lock:
            if symbol not in ltp_streams or not ltp_streams[symbol]:
                # No clients listening, exit thread
                break
        
        try:
            ltp = neo_api.get_ltp(symbol)
            
            with ltp_lock:
                if symbol in ltp_streams:
                    # Send to all connected clients
                    dead_queues = []
                    for client_queue in ltp_streams[symbol]:
                        try:
                            client_queue.put({
                                "symbol": symbol,
                                "ltp": ltp,
                                "time": datetime.now().strftime("%H:%M:%S")
                            })
                        except:
                            dead_queues.append(client_queue)
                    
                    # Clean up dead connections
                    for dead_queue in dead_queues:
                        ltp_streams[symbol].remove(dead_queue)
        
        except Exception as e:
            print(f"LTP streaming error for {symbol}: {e}")
        
        time.sleep(0.5)  # 2Hz refresh

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# OCO TRADE MANAGER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def manage_trade_oco(trade_id, symbol, side, qty, sl_points, tgt_points):
    """Execute and manage OCO trade"""
    try:
        # Execute market order
        add_trade_message(trade_id, f"Placing MARKET {side} order for {qty} {symbol}")
        
        entry_order = neo_api.place_order(
            symbol=symbol,
            side=side,
            quantity=qty,
            order_type="MARKET"
        )
        
        entry_price = entry_order["avg_price"]
        
        # Calculate SL and Target prices
        if side == "B":
            sl_price = entry_price - sl_points
            tgt_price = entry_price + tgt_points
            exit_side = "S"
        else:
            sl_price = entry_price + sl_points
            tgt_price = entry_price - tgt_points
            exit_side = "B"
        
        update_trade_status(
            trade_id,
            "ENTERED",
            entry_price=entry_price,
            sl_price=sl_price,
            target_price=tgt_price
        )
        add_trade_message(trade_id, f"✅ ENTERED @ ₹{entry_price:,.2f}")
        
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
        
        update_trade_status(trade_id, "MONITORING", sl_id=sl_id, tgt_id=tgt_id)
        add_trade_message(trade_id, f"🛡️ SL placed @ ₹{sl_price:,.2f}")
        add_trade_message(trade_id, f"🎯 Target placed @ ₹{tgt_price:,.2f}")
        
        # Monitor OCO logic
        while True:
            sl_status = neo_api.get_order_status(sl_id)
            tgt_status = neo_api.get_order_status(tgt_id)
            
            # Stop-Loss hit
            if sl_status == "COMPLETE":
                neo_api.cancel_order(tgt_id)
                
                pnl = -sl_points * qty if side == "B" else sl_points * qty
                update_statistics(pnl, False)
                
                update_trade_status(
                    trade_id,
                    "CLOSED_SL",
                    exit_price=sl_price,
                    pnl=pnl
                )
                add_trade_message(trade_id, f"❌ STOP-LOSS HIT | P&L: ₹{pnl:,.2f}")
                break
            
            # Target hit
            if tgt_status == "COMPLETE":
                neo_api.cancel_order(sl_id)
                
                pnl = tgt_points * qty if side == "B" else -tgt_points * qty
                update_statistics(pnl, True)
                
                update_trade_status(
                    trade_id,
                    "CLOSED_TARGET",
                    exit_price=tgt_price,
                    pnl=pnl
                )
                add_trade_message(trade_id, f"🎉 TARGET HIT | P&L: ₹{pnl:,.2f}")
                break
            
            time.sleep(0.5)
    
    except Exception as e:
        update_trade_status(trade_id, "ERROR", error=str(e))
        add_trade_message(trade_id, f"❌ ERROR: {str(e)}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FLASK ROUTES
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.route('/')
def index():
    """Serve main trading interface"""
    return render_template('index.html')

@app.route('/api/ltp/<symbol>')
def get_ltp(symbol):
    """Get current LTP for a symbol"""
    try:
        ltp = neo_api.get_ltp(symbol.upper())
        return jsonify({
            "success": True,
            "symbol": symbol.upper(),
            "ltp": ltp,
            "time": datetime.now().strftime("%H:%M:%S")
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/ltp/stream/<symbol>')
def stream_ltp(symbol):
    """Server-Sent Events endpoint for real-time LTP"""
    symbol = symbol.upper()
    
    def generate():
        # Create queue for this client
        client_queue = queue.Queue()
        
        # Register client
        with ltp_lock:
            if symbol not in ltp_streams:
                ltp_streams[symbol] = []
                # Start background streaming thread
                threading.Thread(
                    target=stream_ltp_background,
                    args=(symbol,),
                    daemon=True
                ).start()
            ltp_streams[symbol].append(client_queue)
        
        try:
            while True:
                # Get LTP update from queue
                data = client_queue.get()
                yield f"data: {json.dumps(data)}\n\n"
        except GeneratorExit:
            # Client disconnected
            with ltp_lock:
                if symbol in ltp_streams and client_queue in ltp_streams[symbol]:
                    ltp_streams[symbol].remove(client_queue)
    
    return Response(generate(), mimetype='text/event-stream')

@app.route('/api/trade/submit', methods=['POST'])
def submit_trade():
    """Submit new trade"""
    try:
        data = request.json
        
        trade_id = str(uuid.uuid4())[:8]
        symbol = data['symbol'].upper()
        side = data['side'].upper()
        qty = int(data['quantity'])
        sl_points = float(data['sl_points'])
        tgt_points = float(data['target_points'])
        
        # Register trade
        register_trade(trade_id, symbol, side, qty)
        
        # Start trade manager in background
        threading.Thread(
            target=manage_trade_oco,
            args=(trade_id, symbol, side, qty, sl_points, tgt_points),
            daemon=True
        ).start()
        
        return jsonify({
            "success": True,
            "trade_id": trade_id,
            "message": f"Trade {trade_id} submitted"
        })
    
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/trades')
def get_trades():
    """Get all trades"""
    with trades_lock:
        return jsonify({
            "success": True,
            "trades": list(trades_registry.values())
        })

@app.route('/api/trade/<trade_id>')
def get_trade(trade_id):
    """Get specific trade details"""
    with trades_lock:
        if trade_id in trades_registry:
            return jsonify({
                "success": True,
                "trade": trades_registry[trade_id]
            })
        return jsonify({"success": False, "error": "Trade not found"}), 404

@app.route('/api/statistics')
def get_statistics():
    """Get trading statistics"""
    with stats_lock:
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        with trades_lock:
            active_trades = sum(
                1 for t in trades_registry.values()
                if t['status'] in ['PENDING', 'ENTERED', 'MONITORING']
            )
        
        return jsonify({
            "success": True,
            "statistics": {
                "total_trades": total_trades,
                "winning_trades": winning_trades,
                "win_rate": round(win_rate, 1),
                "total_pnl": total_pnl,
                "active_trades": active_trades
            }
        })

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MAIN ENTRY POINT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == '__main__':
    print("\n" + "="*70)
    print("🚀 KOTAK NEO OCO TRADING - WEB INTERFACE")
    print("="*70)
    print("\n📊 Dashboard URL: http://localhost:5000")
    print("\n✅ Features:")
    print("   • Real-time LTP streaming")
    print("   • Live trade monitoring")
    print("   • OCO order management")
    print("   • Statistics dashboard")
    print("\n⚡ Starting server...\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
