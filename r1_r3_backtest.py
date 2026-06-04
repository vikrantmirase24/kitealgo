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

# Terminal par saari entries bina hide kiye dekhne ke liye settings
pd.set_option('display.max_rows', None)
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 1000)

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= STOCKS LIST =================
STOCKS = [
    "NETWEB", "MOTILALOFS", "NTPC", "ASIANPAINT", "GRAVESCOT", 
    "TATACONSUM", 
    # "GICRE", "POWERMECH", "SHREEPUSHK", "BSOFT", 
    # "HAL", "YATHARTH"
]

# ================= INDICATORS CALCULATION =================
def calculate_rsi(df, period=12):
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss
    df["rsi"] = 100 - (100 / (1 + rs))
    return df

def calculate_macd(df):
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=24, adjust=False).mean()
    df["macd"] = exp1 - exp2
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()
    return df

def calculate_supertrend(df, period, multiplier):
    df["H-L"] = df["high"] - df["low"]
    df["H-PC"] = abs(df["high"] - df["close"].shift(1))
    df["L-PC"] = abs(df["low"] - df["close"].shift(1))
    tr = df[["H-L", "H-PC", "L-PC"]].max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / period, adjust=False).mean()

    hl2 = (df["high"] + df["low"]) / 2
    upper = hl2 + (multiplier * df["atr"])
    lower = hl2 - (multiplier * df["atr"])

    final_upper = upper.copy()
    final_lower = lower.copy()
    trend = np.ones(len(df))

    for i in range(1, len(df)):
        if df["close"].iloc[i] > final_upper.iloc[i - 1]:
            trend[i] = 1
        elif df["close"].iloc[i] < final_lower.iloc[i - 1]:
            trend[i] = -1
        else:
            trend[i] = trend[i - 1]
            if trend[i] == 1:
                final_lower.iloc[i] = max(lower.iloc[i], final_lower.iloc[i - 1])
            else:
                final_upper.iloc[i] = min(upper.iloc[i], final_upper.iloc[i - 1])
    
    return trend

# ================= BACKTEST ENGINE =================
def backtest_hybrid_strategy():
    start_date = datetime(2026, 5, 1)   # 1 May 2026
    end_date = datetime(2026, 5, 27)    # 27 May 2026
    
    print(f"🎬 Starting Strict Backtest from {start_date.strftime('%d-%m-%Y')} to {end_date.strftime('%d-%m-%Y')}...")
    
    # Fetch Instrument Tokens
    instrument_dump = kite.instruments("NSE")
    instrument_df = pd.DataFrame(instrument_dump)
    
    token_map = {}
    for stock in STOCKS:
        row = instrument_df[instrument_df["tradingsymbol"] == stock]
        if not row.empty:
            token_map[stock] = int(row.iloc[0]["instrument_token"])

    all_signals = []

    for stock, token in token_map.items():
        print(f"🔍 Fetching & Processing: {stock}")
        try:
            current_start = start_date
            df_list = []
            
            while current_start <= end_date:
                current_end = min(current_start + timedelta(days=5), end_date)
                data = kite.historical_data(
                    instrument_token=token,
                    from_date=current_start.date(),
                    to_date=current_end.date(),
                    interval="minute"
                )
                if data:
                    df_list.append(pd.DataFrame(data))
                current_start = current_end + timedelta(days=1)
                time.sleep(0.3)

            if not df_list:
                continue
                
            df = pd.concat(df_list).drop_duplicates().reset_index(drop=True)
            if df.empty or len(df) < 50:
                continue

            # Calculate Indicators
            df = calculate_rsi(df, 12)
            df = calculate_macd(df)
            df["st1"] = calculate_supertrend(df.copy(), 18, 3)
            df["st2"] = calculate_supertrend(df.copy(), 12, 2.5)

            # Strict processing loop
            for i in range(5, len(df)):
                row = df.iloc[i]
                prev = df.iloc[i - 1]

                # 1. Time Filter (09:25 to 15:00)
                candle_time = pd.to_datetime(row["date"])
                curr_time = candle_time.time()
                start_limit = datetime.strptime("09:25", "%H:%M").time()
                end_limit = datetime.strptime("15:00", "%H:%M").time()
                
                if not (start_limit <= curr_time <= end_limit):
                    continue

                # 2. Candle Size Filter (< 1%)
                candle_range = row["high"] - row["low"]
                candle_pct = (candle_range / row["close"]) * 100
                if candle_pct > 1:
                    continue

                # 3. Supertrend STRICT Flips (Usi exact candle par dono flip hone chahiye)
                st_buy_flip = (row["st1"] == 1 and row["st2"] == 1) and (prev["st1"] == -1 or prev["st2"] == -1)
                st_sell_flip = (row["st1"] == -1 and row["st2"] == -1) and (prev["st1"] == 1 or prev["st2"] == 1)

                signal = None
                macd_cross_time = None
                macd_val = None

                # ================= BUY HYBRID CHECK =================
                if st_buy_flip and row["rsi"] >= 70:
                    # Lookback restricted up to the exact current candle index i
                    for lb in range(i - 3, i + 1):
                        c_red = df["signal_line"].iloc[lb]
                        p_red = df["signal_line"].iloc[lb - 1]
                        c_black = df["macd"].iloc[lb]
                        p_black = df["macd"].iloc[lb - 1]

                        crossover = (p_black <= p_red and c_black > c_red) or (p_black < p_red and c_black >= c_red)
                        
                        if crossover and (0 < c_red <= 0.80):
                            signal = "BUY"
                            macd_cross_time = pd.to_datetime(df["date"].iloc[lb]).strftime("%H:%M")
                            macd_val = round(c_red, 3)
                            break

                # ================= SELL HYBRID CHECK =================
                elif st_sell_flip and row["rsi"] <= 30:
                    for lb in range(i - 3, i + 1):
                        c_red = df["signal_line"].iloc[lb]
                        p_red = df["signal_line"].iloc[lb - 1]
                        c_black = df["macd"].iloc[lb]
                        p_black = df["macd"].iloc[lb - 1]

                        crossover = (p_black >= p_red and c_black < c_red) or (p_black > p_red and c_black <= c_red)

                        if crossover and (-0.80 <= c_red < 0):
                            signal = "SELL"
                            macd_cross_time = pd.to_datetime(df["date"].iloc[lb]).strftime("%H:%M")
                            macd_val = round(c_red, 3)
                            break

                # Record Signal
                if signal:
                    all_signals.append({
                        "Stock": stock,
                        "Date/Time": candle_time.strftime("%Y-%m-%d %H:%M"),
                        "Signal": signal,
                        "Price": round(row["close"], 2),
                        "RSI": round(row["rsi"], 2),
                        "Candle Size": f"{round(candle_pct, 2)}%",
                        "MACD Cross Time": macd_cross_time,
                        "Signal Line Value": macd_val
                    })

        except Exception as e:
            print(f"❌ Error backtesting {stock}: {e}")

    # Generate Report
    print("\n======================= FINAL REPORT =======================")
    if all_signals:
        report_df = pd.DataFrame(all_signals)
        
        # Ab yeh terminal pe saari valid entries dikhayega bina hide kiye
        print(report_df)
        print(f"\n✅ Backtest Complete! Total signals generated: {len(report_df)}")
    else:
        print("⚠️ Is date range mein rules ke mutabik koi trade generate nahi hua.")

if __name__ == "__main__":
    backtest_hybrid_strategy()