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

# Duplicate alerts ko rokne ke liye tracker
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


# ================= INDICATORS CALCULATION =================
def calculate_indicators(df):
    # MACD Calculation
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=24, adjust=False).mean()

    df["macd"] = exp1 - exp2
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()

    # SUPER TREND
    def get_st(temp_df, period, multiplier):
        temp_df["H-L"] = temp_df["high"] - temp_df["low"]
        temp_df["H-PC"] = abs(temp_df["high"] - temp_df["close"].shift(1))
        temp_df["L-PC"] = abs(temp_df["low"] - temp_df["close"].shift(1))

        tr = temp_df[["H-L", "H-PC", "L-PC"]].max(axis=1)
        temp_df["atr"] = tr.ewm(alpha=1 / period, adjust=False).mean()

        hl2 = (temp_df["high"] + temp_df["low"]) / 2
        upper = hl2 + (multiplier * temp_df["atr"])
        lower = hl2 - (multiplier * temp_df["atr"])

        final_upper = upper.copy()
        final_lower = lower.copy()
        trend = np.ones(len(temp_df))

        for i in range(1, len(temp_df)):
            if temp_df["close"].iloc[i] > final_upper.iloc[i - 1]:
                trend[i] = 1
            elif temp_df["close"].iloc[i] < final_lower.iloc[i - 1]:
                trend[i] = -1
            else:
                trend[i] = trend[i - 1]
                if trend[i] == 1:
                    final_lower.iloc[i] = max(lower.iloc[i], final_lower.iloc[i - 1])
                else:
                    final_upper.iloc[i] = min(upper.iloc[i], final_upper.iloc[i - 1])
        return trend

    df["st1"] = get_st(df.copy(), 18, 3)
    df["st2"] = get_st(df.copy(), 12, 2.5)

    return df


# ================= LIVE SCANNER ENGINE =================
def scan_markets():
    print(f"\n📡 Scanning Markets... [{datetime.now().strftime('%H:%M:%S')}]")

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

            # Apply indicators
            df = calculate_indicators(df)

            # i = Index -2 (Hamesha last closed complete candle par trigger hoga)
            i = len(df) - 2
            row = df.iloc[i]
            prev = df.iloc[i - 1]

            dt_obj = row["date"]
            candle_time_ts = int(dt_obj.timestamp())

            # Check duplicate alerts for this stock
            if last_signal_time.get(stock) == candle_time_ts:
                continue

            curr_time = dt_obj.time()
            start_limit = datetime.strptime("09:25", "%H:%M").time()
            end_limit = datetime.strptime("15:00", "%H:%M").time()

            # Time filter
            if not (start_limit <= curr_time <= end_limit):
                continue

            # Candle Size Filter
            candle_range = row["high"] - row["low"]
            one_percent_val = row["close"] * 0.01
            if candle_range > one_percent_val:
                continue

            # Supertrend Flip Conditions
            st_buy_flip = (row["st1"] == 1 and row["st2"] == 1) and (
                prev["st1"] == -1 or prev["st2"] == -1
            )

            st_sell_flip = (row["st1"] == -1 and row["st2"] == -1) and (
                prev["st1"] == 1 or prev["st2"] == 1
            )

            signal = None

            # ================= BUY CHECK =================
            if st_buy_flip:
                macd_confirmed = False
                # Current closed candle (i) aur pichli 3 candles ka window scan
                for lb in range(i - 3, i + 1):
                    if lb <= 0:
                        continue
                    curr_signal = df["signal_line"].iloc[lb]
                    prev_signal = df["signal_line"].iloc[lb - 1]

                    if prev_signal <= 0 and curr_signal >= 0:
                        macd_confirmed = True
                        break

                if macd_confirmed:
                    signal = "BUY"

            # ================= SELL CHECK =================
            elif st_sell_flip:
                macd_confirmed = False
                for lb in range(i - 3, i + 1):
                    if lb <= 0:
                        continue
                    curr_signal = df["signal_line"].iloc[lb]
                    prev_signal = df["signal_line"].iloc[lb - 1]

                    if prev_signal >= 0 and curr_signal <= 0:
                        macd_confirmed = True
                        break

                if macd_confirmed:
                    signal = "SELL"

            # ================= DISPATCH ALERT =================
            if signal:
                last_signal_time[stock] = candle_time_ts
                time_readable = dt_obj.strftime("%H:%M")
                candle_pct = round((candle_range / row["close"]) * 100, 2)

                alert_msg = (
                    f"🚀 *R2 SIGNAL*\n"
                    f"Stock: `{stock}`\n"
                    f"Signal: {signal}\n"
                    f"Price: {row['close']}\n"
                    f"Candle Size: {candle_pct}%\n"
                    f"Time: {time_readable}"
                )

                print(
                    f"🎯 {stock} | {signal} | Price: {row['close']} | Size: {candle_pct}%"
                )
                send_alert(alert_msg)

        except Exception as e:
            print(f"❌ Error scanning {stock}: {e}")


# ================= EXECUTION LOOP =================
if __name__ == "__main__":
    print("🚀 Multi-Stock Scanner started successfully...")
    send_alert("🟢 *R2 Live Multi-Stock Scanner Started Successfully!*")

    while True:
        scan_markets()
        # Data processing time manage karne ke liye 30 seconds sleep interval
        time.sleep(30)


# ================= LIVE RUNNER =================
def run_r2_live(kite_client):

    global kite
    kite = kite_client

    print("🚀 R2 Strategy Running Live...")

    send_alert("🟢 *R2 Strategy Started Successfully!*")

    while True:
        scan_markets()
        time.sleep(30)


# ================= DIRECT RUN =================
if __name__ == "__main__":

    run_r2_live(kite)
