import time
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from kiteconnect import KiteConnect

from config import API_KEY, ACCESS_TOKEN

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= STOCKS =================
# STOCKS = [
#     "WALCHANNAG",
#     "SKIPPER",
#     "STOVEKRAFT",
#     "MOREPENLAB",
#     "SALZAELEC",
#     "FINCABLES",
#     "AARTIIND",
#     "DELTACORP",
#     "AEROFLEX",
#     "IKS",
#     "TATACONSUM",
#     "TATCHEM",
#     "CONCOR",
#     "WABAG",
#     "SERVOTECH",
# ]

STOCKS = [
    "ABB",
    "ADANIENSOL",
    "ADANIGREEN",
    "ADANIPOWER",
    "AMBUJACEM",
    "DMART",
    "BAJAJHLDNG",
    "BEL",
    "BOSCHLTD",
    "BRITANNIA",
    "CGPOWER",
    "CHOLAFIN",
    "CUMMINSIND",
    "DABUR",
    "DIVISLAB",
    "DLF",
    "GODREJCP",
    "HAVELLS",
    "HAL",
    "HINDZINC",
    "HYUNDAI",
    "INDHOTEL",
    "IOC",
    "INDIGO",
    "JINDALSTEL",
    "LTIM",
    "LUPIN",
    "MARICO",
    "MAXHEALTH",
    "NHPC",
    "OFSS",
    "PIDILITIND",
    "PNB",
    "RECLTD",
    "SIEMENS",
    "SOLARINDS",
    "TATAPOWER",
    "TORNTPHARM",
    "TVSMOTOR",
    "UNITDSPR",
    "VBL",
    "VEDL",
    "VOLTAS",
    "ZYDUSLIFE",
    "ICICIPRULI",
    "SBICARD",
    "SHRIRAMFIN",
    "MOTHERSON",
    "TIINDIA",
    "UNIONBANK",
]

# ================= DATE RANGE =================
FROM_DATE = datetime(2026, 5, 1)
TO_DATE = datetime(2026, 5, 23)

# ================= GET TOKENS =================
instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

token_map = {}

for stock in STOCKS:

    row = instrument_df[instrument_df["tradingsymbol"] == stock]

    if not row.empty:
        token_map[stock] = int(row.iloc[0]["instrument_token"])


# ================= RSI =================
def calculate_rsi(df, period=12):

    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()

    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()

    rs = avg_gain / avg_loss

    df["rsi"] = 100 - (100 / (1 + rs))

    return df


# ================= ATR =================
def calculate_atr(df, period=10):

    df["H-L"] = df["high"] - df["low"]

    df["H-PC"] = abs(df["high"] - df["close"].shift(1))

    df["L-PC"] = abs(df["low"] - df["close"].shift(1))

    tr = df[["H-L", "H-PC", "L-PC"]].max(axis=1)

    df["atr"] = tr.ewm(alpha=1 / period, adjust=False).mean()

    return df


# ================= SUPERTREND =================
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


# ================= MACD =================
def calculate_macd(df):

    ema12 = df["close"].ewm(span=12, adjust=False).mean()

    ema24 = df["close"].ewm(span=24, adjust=False).mean()

    df["macd"] = ema12 - ema24

    # 6 EMA Signal Line
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()

    return df


# ================= BACKTEST =================
def run_backtest():

    all_trades = []

    for stock, token in token_map.items():

        try:

            print(f"\n📊 Backtesting {stock}...")

            data = kite.historical_data(
                instrument_token=token,
                from_date=FROM_DATE,
                to_date=TO_DATE,
                interval="minute",
            )

            df = pd.DataFrame(data)

            if df.empty or len(df) < 100:
                continue

            # ================= INDICATORS =================
            df = calculate_rsi(df, 12)

            df = calculate_macd(df)

            st1 = supertrend(df.copy(), 18, 3)
            st2 = supertrend(df.copy(), 12, 2.5)

            df["st1"] = st1["trend"]
            df["st2"] = st2["trend"]

            # ================= LOOP =================
            for i in range(4, len(df)):

                row = df.iloc[i]
                prev = df.iloc[i - 1]

                dt_obj = row["date"]

                # ================= TIME FILTER =================
                current_time = dt_obj.time()

                start_time = datetime.strptime("09:25", "%H:%M").time()

                end_time = datetime.strptime("15:00", "%H:%M").time()

                if not (start_time <= current_time <= end_time):
                    continue

                # ================= CANDLE SIZE FILTER =================
                candle_pct = ((row["high"] - row["low"]) / row["open"]) * 100

                if candle_pct > 1:
                    continue

                # ================= SUPERTREND FLIP =================
                both_green = row["st1"] == 1 and row["st2"] == 1

                both_red = row["st1"] == -1 and row["st2"] == -1

                was_not_green = not (prev["st1"] == 1 and prev["st2"] == 1)

                was_not_red = not (prev["st1"] == -1 and prev["st2"] == -1)

                st_buy_flip = both_green and was_not_green

                st_sell_flip = both_red and was_not_red

                # ================= R1 =================
                r1_buy = st_buy_flip and row["rsi"] >= 70

                r1_sell = st_sell_flip and row["rsi"] <= 30

                # ================= R2 MACD CONDITION =================
                macd_buy_confirmed = False
                macd_sell_confirmed = False

                # Current candle + previous 3 candles
                for lb in range(i - 3, i + 1):

                    if lb <= 0:
                        continue

                    curr_signal = df["signal_line"].iloc[lb]
                    prev_signal = df["signal_line"].iloc[lb - 1]

                    # BUY CROSS
                    if prev_signal <= 0 and curr_signal >= 0:
                        macd_buy_confirmed = True

                    # SELL CROSS
                    if prev_signal >= 0 and curr_signal <= 0:
                        macd_sell_confirmed = True

                r2_buy = st_buy_flip and macd_buy_confirmed

                r2_sell = st_sell_flip and macd_sell_confirmed

                # ================= FINAL COMBINED =================
                final_buy = r1_buy and r2_buy

                final_sell = r1_sell and r2_sell

                signal = None

                if final_buy:
                    signal = "BUY"

                elif final_sell:
                    signal = "SELL"

                # ================= SAVE RESULT =================
                if signal:

                    entry_price = round(row["close"], 2)

                    trade = {
                        "Stock": stock,
                        "Signal": signal,
                        "Date": dt_obj,
                        "Price": entry_price,
                        "RSI": round(row["rsi"], 2),
                        "MACD Signal": round(row["signal_line"], 4),
                        "Candle %": round(candle_pct, 2),
                    }

                    all_trades.append(trade)

                    print(
                        f"🎯 {stock} | "
                        f"{signal} | "
                        f"{dt_obj} | "
                        f"Price: {entry_price}"
                    )

        except Exception as e:

            print(f"❌ Error in {stock}: {e}")

    # ================= FINAL RESULT =================
    result_df = pd.DataFrame(all_trades)

    if not result_df.empty:

        print("\n✅ BACKTEST COMPLETED")
        print(result_df)

    else:

        print("\n❌ No Signals Found")


# ================= RUN =================
if __name__ == "__main__":

    print("🚀 R1 + R2 Combined " "Backtest Started...")

    run_backtest()
