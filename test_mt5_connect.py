import sys, os
sys.path.insert(0, r"C:\Users\27330\Desktop\mt5")

import config
from mt5_connector import MT5Connector

print("Testing MT5 connection...")
print(f"Login: {config.MT5_LOGIN}")
print(f"Server: {config.MT5_SERVER}")

conn = MT5Connector(
    login=config.MT5_LOGIN,
    password=config.MT5_PASSWORD,
    server=config.MT5_SERVER,
    server_alt=config.MT5_SERVER_ALT,
)

if conn.connect():
    print("MT5 Connected!")
    info = conn.get_account_info()
    print(f"Account info: {info}")
    
    # Test getting candles
    df = conn.get_candles("XAUUSD", "M5", 5, 10)
    if df is not None:
        print(f"M5 candles: {len(df)} rows")
        print(df.tail(2))
    else:
        print("Failed to get M5 candles")
    
    conn.disconnect()
else:
    print("MT5 connection FAILED")
