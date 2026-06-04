import time
import requests
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from kiteconnect import KiteConnect

from config import API_KEY, ACCESS_TOKEN, BOT_TOKEN, CHAT_ID
import ssl
import certifi

ssl._create_default_https_context = ssl.create_default_context(cafile=certifi.where())
# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# # ================= TELEGRAM CONFIG =================
# BOT_TOKEN = "8638575009:AAH0Jtw5OPPwq4iET_khu0phKRQoB_g4LfI"
# CHAT_ID = "-1003949622411"  # Group Chat ID

# ================= STOCKS LIST =================
STOCKS = [
    "JSFB",
    "MANORAMA",
    "SPANDANA",
    "MINDTECK",
    "RTNINDIA",
    "POWERMECH",
    "TTML",
    "CLEAN",
    "TATASTEEL",
    "GNFC",
    "BIOCON",
    "BHARAFORGE",
    "MAZDOCK",
    "HAL",
    "PARAS",
    "GRSE",
    "OPTIEMUS",
]

# Duplicate alerts tracker
last_signal_time = {}


# ================= TELEGRAM SENDER =================
def send_alert(message):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        data = {"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"}
        requests.post(url, data=data, timeout=10)
    except Exception as e:
        print("❌ Telegram Error:", e)


# ================= GET INSTRUMENT TOKENS =================
instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

token_map = {}
for stock in STOCKS:
    row = instrument_df[instrument_df["tradingsymbol"] == stock]
    if not row.empty:
        token_map[stock] = int(row.iloc[0]["instrument_token"])


# ================= RSI CALCULATION =================
def calculate_rsi(df, period=12):
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()

    rs = avg_gain / avg_loss
    df["rsi"] = 100 - (100 / (1 + rs))
    return df


# ================= ATR CALCULATION =================
def calculate_atr(df, period=10):
    df["H-L"] = df["high"] - df["low"]
    df["H-PC"] = abs(df["high"] - df["close"].shift(1))
    df["L-PC"] = abs(df["low"] - df["close"].shift(1))

    tr = df[["H-L", "H-PC", "L-PC"]].max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / period, adjust=False).mean()
    return df


# ================= SUPERTREND CALCULATION =================
def supertrend(df, period, multiplier):
    df = calculate_atr(df, period)
    hl2 = (df["high"] + df["low"]) / 2

    df["upperband"] = hl2 + multiplier * df["atr"]
    df["lowerband"] = hl2 - multiplier * df["atr"]

    df["final_upper"] = df["upperband"]
    df["final_lower"] = df["lowerband"]

    trend = [1] * len(df)

    for i in range(1, len(df)):
        if (
            df["upperband"].iloc[i] < df["final_upper"].iloc[i - 1]
            or df["close"].iloc[i - 1] > df["final_upper"].iloc[i - 1]
        ):
            df.at[df.index[i], "final_upper"] = df["upperband"].iloc[i]
        else:
            df.at[df.index[i], "final_upper"] = df["final_upper"].iloc[i - 1]

        if (
            df["lowerband"].iloc[i] > df["final_lower"].iloc[i - 1]
            or df["close"].iloc[i - 1] < df["final_lower"].iloc[i - 1]
        ):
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


# ================= LIVE SCANNER ENGINE =================
def scan_markets():
    print(f"\n📡 Scanning Markets for R1... [{datetime.now().strftime('%H:%M:%S')}]")

    for stock, token in token_map.items():
        try:
            to_date = datetime.now()
            from_date = to_date - timedelta(days=5)

            data = kite.historical_data(
                instrument_token=token,
                from_date=from_date.date(),
                to_date=to_date.date(),
                interval="minute",
            )

            df = pd.DataFrame(data)
            if df.empty or len(df) < 30:
                continue

            # Calculate Indicators
            df = calculate_rsi(df, 12)
            st1 = supertrend(df.copy(), 18, 3)
            st2 = supertrend(df.copy(), 12, 2.5)

            df["st1"] = st1["trend"]
            df["st2"] = st2["trend"]

            # Live Candle execution on last complete closed candle (Index -2)
            i = len(df) - 1
            row = df.iloc[i]
            prev = df.iloc[i - 1]

            dt_obj = row["date"]
            candle_time_ts = int(dt_obj.timestamp())

            # Skip if alert already sent for this candle
            if last_signal_time.get(stock) == candle_time_ts:
                continue

            hour = dt_obj.hour
            minute = dt_obj.minute

            # Time Filter (09:25 to 15:00)
            if (hour < 9) or (hour == 9 and minute < 25):
                continue
            if hour >= 15:
                continue

            # Candle Size Filter (as per your R1 calculation based on Open)
            candle_pct = ((row["high"] - row["low"]) / row["open"]) * 100
            if candle_pct > 1:
                continue

            # Flip Conditions
            both_red = row["st1"] == -1 and row["st2"] == -1
            both_green = row["st1"] == 1 and row["st2"] == 1

            was_not_red = not (prev["st1"] == -1 and prev["st2"] == -1)
            was_not_green = not (prev["st1"] == 1 and prev["st2"] == 1)

            signal = None

            # R1 Strategy Logic
            if both_red and was_not_red and row["rsi"] <= 30:
                signal = "SELL"
            elif both_green and was_not_green and row["rsi"] >= 70:
                signal = "BUY"

            # Dispatch Alert
            if signal:
                last_signal_time[stock] = candle_time_ts
                time_readable = dt_obj.strftime("%H:%M")

                alert_msg = (
                    f"🚀 *R1 SIGNAL*\n"
                    f"Stock: `{stock}`\n"
                    f"Signal: *{signal}*\n"
                    f"Price: `{round(row['close'], 2)}`\n"
                    f"RSI: `{round(row['rsi'], 2)}`\n"
                    f"Candle Size: `{round(candle_pct, 2)}%`\n"
                    f"Time: `{time_readable}`"
                )

                print(
                    f"🎯 {stock} | {signal} | Price: {row['close']} | RSI: {round(row['rsi'], 2)}"
                )
                send_alert(alert_msg)

        except Exception as e:
            print(f"❌ Error scanning {stock}: {e}")


# ================= EXECUTION LOOP =================
if __name__ == "__main__":
    print("🚀 R1 Live Multi-Stock Scanner started successfully...")
    send_alert("🟢 *R1 Live Multi-Stock Scanner Started Successfully!*")

    while True:
        scan_markets()
        time.sleep(5)


# ================= LIVE RUNNER =================
def run_r1_live(kite_client):

    global kite
    kite = kite_client

    print("🚀 R1 Strategy Running Live...")

    send_alert("🟢 *R1 Strategy Started Successfully!*")

    while True:
        scan_markets()
        time.sleep(5)
