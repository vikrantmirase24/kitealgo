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
# BOT_TOKEN = "YOUR_BOT_TOKEN"
# CHAT_ID = "YOUR_CHAT_ID"

# ================= STOCKS =================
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

# ================= DUPLICATE ALERT TRACKER =================
last_signal_time = {}


# ================= TELEGRAM ALERT =================
def send_alert(message):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

        payload = {"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"}

        requests.post(url, data=payload, timeout=10)

    except Exception as e:
        print("❌ Telegram Error:", e)


# ================= FETCH TOKENS =================

instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

token_map = {}

for stock in STOCKS:

    row = instrument_df[instrument_df["tradingsymbol"] == stock]

    if not row.empty:

        token_map[stock] = int(row.iloc[0]["instrument_token"])


# ================= INDICATORS =================
def calculate_indicators(df):

    # ===== MACD =====
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=24, adjust=False).mean()

    df["macd"] = exp1 - exp2
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()

    # ===== SUPERTREND =====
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


# ================= SINGLE STOCK SCAN =================
def scan_stock(stock_name, token):

    try:

        to_date = datetime.now()
        from_date = to_date - timedelta(days=5)

        # ===== FETCH DATA =====
        data = kite.historical_data(
            instrument_token=token,
            from_date=from_date.date(),
            to_date=to_date.date(),
            interval="minute",
        )

        df = pd.DataFrame(data)

        if df.empty or len(df) < 35:
            return

        # ===== INDICATORS =====
        df = calculate_indicators(df)

        # ===== LAST CLOSED CANDLE =====
        i = len(df) - 2

        row = df.iloc[i]
        prev = df.iloc[i - 1]

        candle_time = row["date"]
        candle_ts = int(candle_time.timestamp())

        # ===== DUPLICATE ALERT BLOCK =====
        if last_signal_time.get(stock_name) == candle_ts:
            return

        # ===== TIME FILTER =====
        curr_time = candle_time.time()

        start_limit = datetime.strptime("09:25", "%H:%M").time()

        end_limit = datetime.strptime("15:00", "%H:%M").time()

        if not (start_limit <= curr_time <= end_limit):
            return

        # ===== CANDLE SIZE FILTER =====
        candle_range = row["high"] - row["low"]

        candle_pct = (candle_range / row["close"]) * 100

        if candle_pct > 1:
            return

        # ===== ST FLIP =====
        st_buy_flip = (row["st1"] == 1 and row["st2"] == 1) and (
            prev["st1"] == -1 or prev["st2"] == -1
        )

        st_sell_flip = (row["st1"] == -1 and row["st2"] == -1) and (
            prev["st1"] == 1 or prev["st2"] == 1
        )

        signal = None
        cross_time = None
        cross_val = None

        # ================= BUY =================
        if st_buy_flip:

            for lb in range(i - 3, i + 1):

                c_red = df["signal_line"].iloc[lb]
                p_red = df["signal_line"].iloc[lb - 1]

                c_black = df["macd"].iloc[lb]
                p_black = df["macd"].iloc[lb - 1]

                crossover = (p_black <= p_red and c_black > c_red) or (
                    p_black < p_red and c_black >= c_red
                )

                if crossover and (0 < c_red <= 0.80):

                    signal = "BUY 🟢"

                    cross_time = df["date"].iloc[lb].strftime("%H:%M")

                    cross_val = round(c_red, 3)

                    break

        # ================= SELL =================
        elif st_sell_flip:

            for lb in range(i - 3, i + 1):

                c_red = df["signal_line"].iloc[lb]
                p_red = df["signal_line"].iloc[lb - 1]

                c_black = df["macd"].iloc[lb]
                p_black = df["macd"].iloc[lb - 1]

                crossover = (p_black >= p_red and c_black < c_red) or (
                    p_black > p_red and c_black <= c_red
                )

                if crossover and (-0.80 <= c_red < 0):

                    signal = "SELL 🔴"

                    cross_time = df["date"].iloc[lb].strftime("%H:%M")

                    cross_val = round(c_red, 3)

                    break

        # ================= SEND ALERT =================
        if signal:

            last_signal_time[stock_name] = candle_ts

            time_readable = candle_time.strftime("%H:%M")

            alert_msg = (
                f"🚀 *R3 SIGNAL*\n\n"
                f"📊 Stock: `{stock_name}`\n"
                f"🎯 Signal: *{signal}*\n"
                f"💰 Price: `{round(row['close'], 2)}`\n"
                f"📏 Candle Size: `{round(candle_pct, 2)}%`\n"
                f"🕒 ST Flip Time: `{time_readable}`\n"
                f"⚡ MACD Cross Time: `{cross_time}`\n"
                f"📈 Signal Line: `{cross_val}`"
            )

            print(
                f"🎯 {stock_name} | "
                f"{signal} | "
                f"Price: {row['close']} | "
                f"Cross: {cross_time}"
            )

            send_alert(alert_msg)

    except Exception as e:

        print(f"❌ Error in {stock_name}: {e}")


# ================= LIVE RUNNER =================
def run_r3_live(kite_client):

    global kite
    kite = kite_client

    print("🚀 R3 Strategy Running Live...")

    send_alert("🟢 *R3 Strategy Started Successfully!*")

    while True:

        now = datetime.now()

        if now.weekday() <= 4:

            if (
                (now.hour == 9 and now.minute >= 15)
                or (10 <= now.hour < 15)
                or (now.hour == 15 and now.minute <= 30)
            ):

                print(f"\n📡 R3 Scanning... [{now.strftime('%H:%M:%S')}]")

                for stock, token in token_map.items():

                    scan_stock(stock, token)

                time.sleep(60 - datetime.now().second)

            else:

                print("💤 Market Closed...")
                time.sleep(300)

        else:

            print("📅 Weekend...")
            time.sleep(3600)


# ================= DIRECT RUN =================
if __name__ == "__main__":

    run_r3_live(kite)
