import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from kiteconnect import KiteConnect

from config import API_KEY, ACCESS_TOKEN

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= STOCKS =================
STOCKS = [
    "WALCHANNAG",
    "JWL",
    "SKIPPER",
    "RAMCOSYS",
    "STOVEKRAFT",
    "MOREPENLAB",
    "SALZAELEC",
    "FINCABLES",
    "AARTIIND",
    "TECHM",
    "DELTACORP",
    "INFY",
    "AEROFLEX",
    "IKS",
    "M&M",
    "TATACONSUM",
    "TATCHEM",
    "CONCOR",
    "WABAG",
    "SERVOTECH",
]

# ================= TOKEN MAP =================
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

    avg_gain = gain.ewm(alpha=1 / period).mean()
    avg_loss = loss.ewm(alpha=1 / period).mean()

    rs = avg_gain / avg_loss

    df["rsi"] = 100 - (100 / (1 + rs))

    return df


# ================= ATR =================
def calculate_atr(df, period=10):

    df["H-L"] = df["high"] - df["low"]
    df["H-PC"] = abs(df["high"] - df["close"].shift(1))
    df["L-PC"] = abs(df["low"] - df["close"].shift(1))

    tr = df[["H-L", "H-PC", "L-PC"]].max(axis=1)

    df["atr"] = tr.ewm(alpha=1 / period).mean()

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


# ================= FETCH DATA =================
def fetch_data(token):

    to_date = datetime.now()

    from_date = to_date - timedelta(days=30)

    data = kite.historical_data(
        instrument_token=token,
        to_date="2026-05-19",
        from_date="2026-05-01",
        interval="minute",
    )

    df = pd.DataFrame(data)

    return df


# ================= BACKTEST =================
all_trades = []

for stock, token in token_map.items():

    print(f"\n🔍 Backtesting {stock}")

    df = fetch_data(token)

    if df.empty:
        continue

    # Indicators
    df = calculate_rsi(df, 12)

    st1 = supertrend(df.copy(), 18, 3)
    st2 = supertrend(df.copy(), 12, 2.5)

    df["st1"] = st1["trend"]
    df["st2"] = st2["trend"]

    # ================= SIGNAL LOOP =================
    for i in range(1, len(df) - 5):

        row = df.iloc[i]
        prev = df.iloc[i - 1]

        time_obj = row["date"]

        hour = time_obj.hour
        minute = time_obj.minute

        # ================= TIME FILTER =================

        # Skip before 9:25
        if (hour < 9) or (hour == 9 and minute < 25):
            continue

        # Skip after 3:00
        if hour >= 15:
            continue

        candle_pct = ((row["high"] - row["low"]) / row["open"]) * 100

        if candle_pct > 1:
            continue

        both_red = row["st1"] == -1 and row["st2"] == -1
        both_green = row["st1"] == 1 and row["st2"] == 1

        was_not_red = not (prev["st1"] == -1 and prev["st2"] == -1)

        was_not_green = not (prev["st1"] == 1 and prev["st2"] == 1)

        signal = None

        if both_red and was_not_red and row["rsi"] <= 30:
            signal = "SELL"

        elif both_green and was_not_green and row["rsi"] >= 70:
            signal = "BUY"

        if signal:

            entry = row["close"]

            future = df.iloc[i + 5]

            exit_price = future["close"]

            if signal == "BUY":
                pnl = exit_price - entry
            else:
                pnl = entry - exit_price

            all_trades.append(
                {
                    "Stock": stock,
                    "Time": row["date"],
                    "Signal": signal,
                    "RSI": round(row["rsi"], 2),
                    "Candle %": round(candle_pct, 2),
                }
            )

# ================= RESULTS =================
results = pd.DataFrame(all_trades)

print("\n==============================")
print("📊 BACKTEST RESULTS")
print("==============================")

pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", None)

print(results.to_string(index=False))

print("\nTotal Trades:", len(results))
