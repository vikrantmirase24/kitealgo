import numpy as np
import pandas as pd
from datetime import datetime
from kiteconnect import KiteConnect

from config import API_KEY, ACCESS_TOKEN

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= STOCKS =================
STOCKS = [
    "TECHM",
    "AEROFLEX",
    "WALCHANNAG",
    "SKIPPER",
]

# ================= DATE =================
FROM_DATE = datetime(2026, 5, 1)
TO_DATE = datetime(2026, 5, 22)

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


# ================= EMA =================
def calculate_ema(df):

    # RED
    df["ema6"] = df["close"].ewm(span=6, adjust=False).mean()

    # BLUE
    df["ema12"] = df["close"].ewm(span=12, adjust=False).mean()

    # PINK
    df["ema24"] = df["close"].ewm(span=24, adjust=False).mean()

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

            df.at[df.index[i], "final_upper"] = (
                df["final_upper"].iloc[i - 1]
            )

        if (
            df["lowerband"].iloc[i] > df["final_lower"].iloc[i - 1]
            or df["close"].iloc[i - 1] < df["final_lower"].iloc[i - 1]
        ):

            df.at[df.index[i], "final_lower"] = df["lowerband"].iloc[i]

        else:

            df.at[df.index[i], "final_lower"] = (
                df["final_lower"].iloc[i - 1]
            )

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

    ema12_macd = df["close"].ewm(span=12, adjust=False).mean()

    ema24_macd = df["close"].ewm(span=24, adjust=False).mean()

    df["macd"] = ema12_macd - ema24_macd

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
            df = calculate_rsi(df)

            df = calculate_ema(df)

            df = calculate_macd(df)

            st1 = supertrend(df.copy(), 18, 3)

            st2 = supertrend(df.copy(), 12, 2.5)

            df["st1"] = st1["trend"]

            df["st2"] = st2["trend"]

            # ================= MAIN LOOP =================
            for i in range(10, len(df)):

                row = df.iloc[i]

                prev = df.iloc[i - 1]

                dt_obj = row["date"]

                # ================= TIME FILTER =================
                current_time = dt_obj.time()

                start_time = datetime.strptime(
                    "09:25", "%H:%M"
                ).time()

                end_time = datetime.strptime(
                    "15:00", "%H:%M"
                ).time()

                if not (start_time <= current_time <= end_time):
                    continue

                # ================= CANDLE FILTER =================
                candle_pct = (
                    (row["high"] - row["low"]) / row["open"]
                ) * 100

                if candle_pct > 1:
                    continue

                # ================= SUPERTREND FLIP =================
                both_green = (
                    row["st1"] == 1 and row["st2"] == 1
                )

                both_red = (
                    row["st1"] == -1 and row["st2"] == -1
                )

                was_not_green = not (
                    prev["st1"] == 1 and prev["st2"] == 1
                )

                was_not_red = not (
                    prev["st1"] == -1 and prev["st2"] == -1
                )

                st_buy_flip = both_green and was_not_green

                st_sell_flip = both_red and was_not_red

                # ================= R1 =================
                r1_buy = st_buy_flip and row["rsi"] >= 70

                r1_sell = st_sell_flip and row["rsi"] <= 30

                # ================= R2 MACD =================
                macd_buy_confirmed = False

                macd_sell_confirmed = False

                for lb in range(i - 3, i + 1):

                    if lb <= 0:
                        continue

                    curr_macd = df["macd"].iloc[lb]

                    curr_signal = df["signal_line"].iloc[lb]

                    prev_macd = df["macd"].iloc[lb - 1]

                    prev_signal = df["signal_line"].iloc[lb - 1]

                    # BUY MACD CROSS
                    buy_macd_cross = (
                        prev_macd <= prev_signal
                        and curr_macd > curr_signal
                    )

                    # SELL MACD CROSS
                    sell_macd_cross = (
                        prev_macd >= prev_signal
                        and curr_macd < curr_signal
                    )

                    if buy_macd_cross:
                        macd_buy_confirmed = True

                    if sell_macd_cross:
                        macd_sell_confirmed = True

                r2_buy = st_buy_flip and macd_buy_confirmed

                r2_sell = st_sell_flip and macd_sell_confirmed

                # ================= EMA CONDITIONS =================
                ema_buy_confirmed = False

                ema_sell_confirmed = False

                buy_cross_12_found = False
                buy_cross_24_found = False

                sell_cross_12_found = False
                sell_cross_24_found = False

                # Previous 3 candle check
                for lb in range(i - 3, i + 1):

                    if lb <= 0:
                        continue

                    curr_ema6 = df["ema6"].iloc[lb]
                    curr_ema12 = df["ema12"].iloc[lb]
                    curr_ema24 = df["ema24"].iloc[lb]

                    prev_ema6 = df["ema6"].iloc[lb - 1]
                    prev_ema12 = df["ema12"].iloc[lb - 1]
                    prev_ema24 = df["ema24"].iloc[lb - 1]

                    # BUY CROSS 12
                    if (
                        prev_ema6 <= prev_ema12
                        and curr_ema6 > curr_ema12
                    ):
                        buy_cross_12_found = True

                    # BUY CROSS 24
                    if (
                        prev_ema6 <= prev_ema24
                        and curr_ema6 > curr_ema24
                    ):
                        buy_cross_24_found = True

                    # SELL CROSS 12
                    if (
                        prev_ema6 >= prev_ema12
                        and curr_ema6 < curr_ema12
                    ):
                        sell_cross_12_found = True

                    # SELL CROSS 24
                    if (
                        prev_ema6 >= prev_ema24
                        and curr_ema6 < curr_ema24
                    ):
                        sell_cross_24_found = True

                # FINAL EMA BUY
                if (
                    buy_cross_12_found
                    and buy_cross_24_found
                    and row["ema6"] > row["ema12"]
                    and row["ema6"] > row["ema24"]
                ):
                    ema_buy_confirmed = True

                # FINAL EMA SELL
                if (
                    sell_cross_12_found
                    and sell_cross_24_found
                    and row["ema6"] < row["ema12"]
                    and row["ema6"] < row["ema24"]
                ):
                    ema_sell_confirmed = True

                # ================= FINAL CONDITIONS =================
                final_buy = (
                    r1_buy
                    and r2_buy
                    and ema_buy_confirmed
                )

                final_sell = (
                    r1_sell
                    and r2_sell
                    and ema_sell_confirmed
                )

                signal = None

                if final_buy:
                    signal = "BUY"

                elif final_sell:
                    signal = "SELL"

                # ================= SAVE RESULT =================
                if signal:

                    trade = {
                        "Stock": stock,
                        "Signal": signal,
                        "Date": dt_obj,
                        "Price": round(row["close"], 2),
                        "RSI": round(row["rsi"], 2),
                        "EMA6": round(row["ema6"], 2),
                        "EMA12": round(row["ema12"], 2),
                        "EMA24": round(row["ema24"], 2),
                        "MACD": round(row["macd"], 4),
                        "SignalLine": round(
                            row["signal_line"], 4
                        ),
                        "Candle %": round(candle_pct, 2),
                    }

                    all_trades.append(trade)

                    print(
                        f"🎯 {stock} | "
                        f"{signal} | "
                        f"{dt_obj} | "
                        f"Price: {row['close']}"
                    )

        except Exception as e:

            print(f"❌ Error in {stock}: {e}")

    # ================= FINAL RESULT =================
    result_df = pd.DataFrame(all_trades)

    if not result_df.empty:

        print("\n✅ BACKTEST COMPLETED\n")

        print(result_df)

    else:

        print("\n❌ No Signals Found")


# ================= RUN =================
if __name__ == "__main__":

    print("🚀 EMA + R1 + R2 Backtest Started...")

    run_backtest()