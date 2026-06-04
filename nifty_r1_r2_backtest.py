import ssl
import time
import certifi
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from kiteconnect import KiteConnect
from config import API_KEY, ACCESS_TOKEN

# SSL Bypass for Certifi
ssl._create_default_https_context = ssl.create_default_context(cafile=certifi.where())

# Terminal display settings to show everything clearly
pd.set_option('display.max_rows', None)
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 1000)

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= DATE RANGE =================
FROM_DATE = datetime(2026, 4, 1)    # 1 May 2026
TO_DATE = datetime(2026, 4, 30)      # 27 May 2026

# ================= GET NIFTY 50 TOKEN =================
# Nifty 50 Index standard identifier
NIFTY_SYMBOL = "NIFTY 50"
instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

# Nifty 50 continuous index token extract kar rahe hain
nifty_row = instrument_df[instrument_df["tradingsymbol"] == NIFTY_SYMBOL]
if not nifty_row.empty:
    NIFTY_TOKEN = int(nifty_row.iloc[0]["instrument_token"])
    print(f"✅ Nifty 50 Token Found: {NIFTY_TOKEN}")
else:
    # Default fallback token for Nifty 50 Index if API response changes
    NIFTY_TOKEN = 256265
    print(f"⚠️ Nifty 50 Token fallback used: {NIFTY_TOKEN}")

# ================= INDICATORS =================
def calculate_rsi(df, period=12):
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss
    df["rsi"] = 100 - (100 / (1 + rs))
    return df

def calculate_atr(df, period=10):
    df["H-L"] = df["high"] - df["low"]
    df["H-PC"] = abs(df["high"] - df["close"].shift(1))
    df["L-PC"] = abs(df["low"] - df["close"].shift(1))
    tr = df[["H-L", "H-PC", "L-PC"]].max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / period, adjust=False).mean()
    return df

def supertrend(df, period, multiplier):
    df = calculate_atr(df, period)
    hl2 = (df["high"] + df["low"]) / 2
    df["upperband"] = hl2 + multiplier * df["atr"]
    df["lowerband"] = hl2 - multiplier * df["atr"]
    df["final_upper"] = df["upperband"]
    df["final_lower"] = df["lowerband"]
    trend = [1] * len(df)

    for i in range(1, len(df)):
        if df["upperband"].iloc[i] < df["final_upper"].iloc[i - 1] or df["close"].iloc[i - 1] > df["final_upper"].iloc[i - 1]:
            df.at[df.index[i], "final_upper"] = df["upperband"].iloc[i]
        else:
            df.at[df.index[i], "final_upper"] = df["final_upper"].iloc[i - 1]

        if df["lowerband"].iloc[i] > df["final_lower"].iloc[i - 1] or df["close"].iloc[i - 1] < df["final_lower"].iloc[i - 1]:
            df.at[df.index[i], "final_lower"] = df["lowerband"].iloc[i]
        else:
            df.at[df.index[i], "final_lower"] = df["final_lower"].iloc[i - 1]

        if df["close"].iloc[i] > df["final_upper"].iloc[i - 1]:
            trend[i] = 1
        elif df["close"].iloc[i] < df["final_lower"].iloc[i - 1]:
            trend[i] = -1
        else:
            trend[i] = trend[i - 1]

    df["trend"] = trend
    return df

def calculate_macd(df):
    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema24 = df["close"].ewm(span=24, adjust=False).mean()
    df["macd"] = ema12 - ema24
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()
    return df

# ================= BACKTEST ENGINE =================
def run_index_backtest():
    all_trades = []
    print(f"\n🎬 Starting NIFTY 50 Index Backtest from {FROM_DATE.strftime('%d-%m-%Y')} to {TO_DATE.strftime('%d-%m-%Y')}...")

    try:
        current_start = FROM_DATE
        df_list = []
        
        # Split into chunks to maintain Zerodha historical 1-min data limits
        while current_start <= TO_DATE:
            current_end = min(current_start + timedelta(days=5), TO_DATE)
            data = kite.historical_data(
                instrument_token=NIFTY_TOKEN,
                from_date=current_start.date(),
                to_date=current_end.date(),
                interval="minute"
            )
            if data:
                df_list.append(pd.DataFrame(data))
            current_start = current_end + timedelta(days=1)
            time.sleep(0.3)

        if not df_list:
            print("❌ No historical data received from Kite API.")
            return
            
        df = pd.concat(df_list).drop_duplicates().reset_index(drop=True)
        if df.empty or len(df) < 100:
            print("❌ Extracted dataset has insufficient candle periods.")
            return

        # Indicator Calculations
        df = calculate_rsi(df, 12)
        df = calculate_macd(df)
        st1 = supertrend(df.copy(), 18, 3)
        st2 = supertrend(df.copy(), 12, 2.5)
        df["st1"] = st1["trend"]
        df["st2"] = st2["trend"]

        # Loop processing
        for i in range(4, len(df)):
            row = df.iloc[i]
            prev = df.iloc[i - 1]
            dt_obj = row["date"]

            # 1. Time Filter
            current_time = dt_obj.time()
            start_time = datetime.strptime("09:25", "%H:%M").time()
            end_time = datetime.strptime("15:00", "%H:%M").time()
            if not (start_time <= current_time <= end_time):
                continue

            # 2. Candle Size Filter (< 1%)
            candle_pct = ((row["high"] - row["low"]) / row["open"]) * 100
            if candle_pct > 1:
                continue

            # 3. Supertrend strict crossover checks
            both_green = (row["st1"] == 1 and row["st2"] == 1)
            both_red = (row["st1"] == -1 and row["st2"] == -1)
            was_not_green = not (prev["st1"] == 1 and prev["st2"] == 1)
            was_not_red = not (prev["st1"] == -1 and prev["st2"] == -1)

            st_buy_flip = both_green and was_not_green
            st_sell_flip = both_red and was_not_red

            # R1 Evaluation
            r1_buy = st_buy_flip and row["rsi"] >= 65
            r1_sell = st_sell_flip and row["rsi"] <= 35

            # R2 Evaluation
            macd_buy_confirmed = False
            macd_sell_confirmed = False

            for lb in range(i - 3, i + 1):
                if lb <= 0:
                    continue
                curr_signal = df["signal_line"].iloc[lb]
                prev_signal = df["signal_line"].iloc[lb - 1]

                if prev_signal <= 0 and curr_signal >= 0:
                    macd_buy_confirmed = True
                if prev_signal >= 0 and curr_signal <= 0:
                    macd_sell_confirmed = True

            r2_buy = st_buy_flip and macd_buy_confirmed
            r2_sell = st_sell_flip and macd_sell_confirmed

            # Combined Logic
            final_buy = r1_buy and r2_buy
            final_sell = r1_sell and r2_sell

            signal = None
            if final_buy:
                signal = "BUY"
            elif final_sell:
                signal = "SELL"

            if signal:
                entry_price = round(row["close"], 2)
                trade = {
                    "Instrument": "NIFTY 50 Index",
                    "Signal": signal,
                    "Date/Time": dt_obj.strftime("%Y-%m-%d %H:%M"),
                    "Price": entry_price,
                    "RSI": round(row["rsi"], 2),
                    "MACD Signal Line": round(row["signal_line"], 4),
                    "Candle %": round(candle_pct, 2)
                }
                all_trades.append(trade)
                print(f"🎯 MATCH | {signal} | {dt_obj.strftime('%Y-%m-%d %H:%M')} | Price: {entry_price}")

    except Exception as e:
        print(f"❌ Error in processing loop: {e}")

    # Results rendering
    print("\n======================= FINAL NIFTY REPORT =======================")
    if all_trades:
        result_df = pd.DataFrame(all_trades)
        print(result_df)
        print(f"\n✅ Backtest Complete! Total Nifty signals: {len(result_df)}")
    else:
        print("❌ May 2026 ke pure range mein Nifty 50 Index par exact condition match nahi hui.")

if __name__ == "__main__":
    run_index_backtest()