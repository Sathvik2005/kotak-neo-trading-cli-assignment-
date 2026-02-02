"""
Configuration Management for Kotak Neo Trading CLI
===================================================

Centralized configuration for API credentials, trading parameters,
and system settings.

For production: Use environment variables or secure vault for credentials
"""

import os
from typing import Dict, Any


class Config:
    """Trading CLI Configuration"""
    
    # API CREDENTIALS (Use environment variables in production)
    NEO_API_KEY = os.getenv("NEO_API_KEY", "")
    NEO_API_SECRET = os.getenv("NEO_API_SECRET", "")
    NEO_CONSUMER_KEY = os.getenv("NEO_CONSUMER_KEY", "")
    NEO_CONSUMER_SECRET = os.getenv("NEO_CONSUMER_SECRET", "")
    NEO_MOBILE_NUMBER = os.getenv("NEO_MOBILE_NUMBER", "")
    NEO_PASSWORD = os.getenv("NEO_PASSWORD", "")
    
    # TRADING PARAMETERS
    # Maximum concurrent trades allowed
    MAX_CONCURRENT_TRADES = int(os.getenv("MAX_CONCURRENT_TRADES", "10"))
    
    # Default risk parameters
    DEFAULT_SL_POINTS = float(os.getenv("DEFAULT_SL_POINTS", "10.0"))
    DEFAULT_TARGET_POINTS = float(os.getenv("DEFAULT_TARGET_POINTS", "20.0"))
    
    # Maximum order quantity per trade
    MAX_QUANTITY = int(os.getenv("MAX_QUANTITY", "1000"))
    
    # Risk per trade (as % of capital)
    RISK_PER_TRADE_PCT = float(os.getenv("RISK_PER_TRADE_PCT", "2.0"))
    
    # SYSTEM SETTINGS
    # LTP refresh rate (seconds)
    LTP_REFRESH_RATE = float(os.getenv("LTP_REFRESH_RATE", "0.5"))
    
    # Order status poll interval (seconds)
    ORDER_POLL_INTERVAL = float(os.getenv("ORDER_POLL_INTERVAL", "0.5"))
    
    # Enable logging to file
    ENABLE_FILE_LOGGING = os.getenv("ENABLE_FILE_LOGGING", "true").lower() == "true"
    
    # Log file path
    LOG_FILE_PATH = os.getenv("LOG_FILE_PATH", "trades.log")
    
    # Use mock API (for testing)
    USE_MOCK_API = os.getenv("USE_MOCK_API", "true").lower() == "true"
    
    # DISPLAY SETTINGS
    # Show detailed trade logs
    VERBOSE_MODE = os.getenv("VERBOSE_MODE", "true").lower() == "true"
    
    # Color output (requires colorama)
    COLOR_OUTPUT = os.getenv("COLOR_OUTPUT", "false").lower() == "true"
    
    # EXCHANGE SETTINGS
    # Default exchange
    DEFAULT_EXCHANGE = os.getenv("DEFAULT_EXCHANGE", "NSE")
    
    # Default product type
    DEFAULT_PRODUCT_TYPE = os.getenv("DEFAULT_PRODUCT_TYPE", "MIS")  # MIS, NRML, CNC
    
    # WATCHLIST (Optional pre-configured symbols)
    WATCHLIST = [
        "RELIANCE",
        "INFY",
        "TCS",
        "HDFCBANK",
        "ICICIBANK",
        "SBIN",
        "TATASTEEL",
        "WIPRO",
        "LT",
        "AXISBANK"
    ]
    
    @classmethod
    def get_all(cls) -> Dict[str, Any]:
        """Get all configuration as dictionary"""
        return {
            key: value
            for key, value in cls.__dict__.items()
            if not key.startswith("_") and not callable(value)
        }
    
    @classmethod
    def validate(cls) -> bool:
        """Validate configuration (check required fields)"""
        if not cls.USE_MOCK_API:
            # In production mode, require credentials
            required = [
                cls.NEO_API_KEY,
                cls.NEO_API_SECRET,
                cls.NEO_CONSUMER_KEY,
                cls.NEO_CONSUMER_SECRET
            ]
            
            if not all(required):
                print("❌ ERROR: Missing API credentials in config")
                print("   Set environment variables or enable USE_MOCK_API")
                return False
        
        # Validate numeric ranges
        if cls.MAX_CONCURRENT_TRADES < 1:
            print("❌ ERROR: MAX_CONCURRENT_TRADES must be >= 1")
            return False
        
        if cls.LTP_REFRESH_RATE < 0.1:
            print("❌ ERROR: LTP_REFRESH_RATE too low (min 0.1s)")
            return False
        
        return True
    
    @classmethod
    def print_config(cls):
        """Print current configuration (hide secrets)"""
        print("\n" + "="*60)
        print("📋 CONFIGURATION")
        print("="*60)
        
        print(f"API Mode: {'Mock (Testing)' if cls.USE_MOCK_API else 'Production'}")
        print(f"Max Concurrent Trades: {cls.MAX_CONCURRENT_TRADES}")
        print(f"LTP Refresh Rate: {cls.LTP_REFRESH_RATE}s")
        print(f"Order Poll Interval: {cls.ORDER_POLL_INTERVAL}s")
        print(f"Default Exchange: {cls.DEFAULT_EXCHANGE}")
        print(f"Default Product: {cls.DEFAULT_PRODUCT_TYPE}")
        print(f"File Logging: {'Enabled' if cls.ENABLE_FILE_LOGGING else 'Disabled'}")
        print(f"Verbose Mode: {'Enabled' if cls.VERBOSE_MODE else 'Disabled'}")
        print(f"Watchlist: {', '.join(cls.WATCHLIST[:5])}...")
        
        print("="*60 + "\n")


# USAGE EXAMPLE
if __name__ == "__main__":
    # Test configuration
    Config.print_config()
    
    if Config.validate():
        print("✅ Configuration valid")
    else:
        print("❌ Configuration invalid")
