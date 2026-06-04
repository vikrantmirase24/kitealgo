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
    "JSFB",
    "SKIPPER",
    "AEROFLEX"
]

# ================= DATE RANGE =================
FROM_DATE = datetime(2026, 5, 1)

# ✅ Aaj ki current date automatically pick hogi
TO_DATE = datetime.now() + timedelta(days=1)

# ================= GET INSTRUMENT TOKENS =================
print("🔄 Fetching Instrument Tokens...")

instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

token_map = {}

for stock in STOCKS:

    row = instrument_df[
        instrument_df["tradingsymbol"] == stock
    ]

    if row.empty:

        print(f"❌ Token not found for {stock}")

    else:

        token = int(row.iloc[0]["instrument_token"])

        token_map[stock] = token

        print(f"✅ {stock} Token: {token}")


# ================= INDICATORS =================
def calculate_indicators(df):

    # ================= MACD =================
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=24, adjust=False).mean()

    df["macd"] = exp1 - exp2
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()

    # ================= SUPERTREND =================
    def get_st(temp_df, period, multiplier):

        temp_df["H-L"] = temp_df["high"] - temp_df["low"]

        temp_df["H-PC"] = abs(
            temp_df["high"] - temp_df["close"].shift(1)
        )

        temp_df["L-PC"] = abs(
            temp_df["low"] - temp_df["close"].shift(1)
        )

        tr = temp_df[["H-L", "H-PC", "L-PC"]].max(axis=1)

        temp_df["atr"] = tr.ewm(
            alpha=1 / period,
            adjust=False
        ).mean()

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

                    final_lower.iloc[i] = max(
                        lower.iloc[i],
                        final_lower.iloc[i - 1]
                    )

                else:

                    final_upper.iloc[i] = min(
                        upper.iloc[i],
                        final_upper.iloc[i - 1]
                    )

        return trend

    df["st1"] = get_st(df.copy(), 18, 3)
    df["st2"] = get_st(df.copy(), 12, 2.5)

    return df


# ================= ALL RESULTS =================
all_results = []

# ================= STOCK LOOP =================
for stock, TOKEN in token_map.items():

    print(f"\n📥 Downloading Historical Data For {stock}...")

    try:

        data = kite.historical_data(
            instrument_token=TOKEN,
            from_date=FROM_DATE,
            to_date=TO_DATE,
            interval="minute",
        )

        df = pd.DataFrame(data)

        if df.empty:

            print(f"❌ No Data Found For {stock}")
            continue

        df["time"] = df["date"].apply(
            lambda x: int(x.timestamp())
        )

        print(f"✅ Total Candles: {len(df)}")

        # ================= APPLY INDICATORS =================
        df = calculate_indicators(df)

        print(f"✅ Indicators Calculated For {stock}")

        # ================= BACKTEST ENGINE =================
        for i in range(30, len(df)):

            row = df.iloc[i]
            prev = df.iloc[i - 1]

            dt_obj = row["date"]

            # ================= TIME FILTER =================
            curr_time = dt_obj.time()

            start_limit = datetime.strptime(
                "09:25",
                "%H:%M"
            ).time()

            end_limit = datetime.strptime(
                "15:00",
                "%H:%M"
            ).time()

            if not (start_limit <= curr_time <= end_limit):
                continue

            # ================= CANDLE SIZE FILTER =================
            candle_range = row["high"] - row["low"]

            one_percent_val = row["close"] * 0.01

            if candle_range > one_percent_val:
                continue

            # ================= ST FLIP =================
            st_buy_flip = (
                (row["st1"] == 1 and row["st2"] == 1)
                and
                (prev["st1"] == -1 or prev["st2"] == -1)
            )

            st_sell_flip = (
                (row["st1"] == -1 and row["st2"] == -1)
                and
                (prev["st1"] == 1 or prev["st2"] == 1)
            )

            signal = None

            macd_cross_time = None

            # ================= BUY CONDITION =================
            if st_buy_flip:

                macd_confirmed = False

                for lb in range(i - 3, i + 1):

                    if lb <= 0:
                        continue

                    curr_signal = df["signal_line"].iloc[lb]
                    prev_signal = df["signal_line"].iloc[lb - 1]

                    # Signal Line 0 Cross Up
                    if prev_signal <= 0 and curr_signal >= 0:

                        macd_confirmed = True

                        macd_cross_time = df.iloc[lb]["date"].strftime("%H:%M")

                        break

                if macd_confirmed:
                    signal = "BUY"

            # ================= SELL CONDITION =================
            elif st_sell_flip:

                macd_confirmed = False

                for lb in range(i - 3, i + 1):

                    if lb <= 0:
                        continue

                    curr_signal = df["signal_line"].iloc[lb]
                    prev_signal = df["signal_line"].iloc[lb - 1]

                    # Signal Line 0 Cross Down
                    if prev_signal >= 0 and curr_signal <= 0:

                        macd_confirmed = True

                        macd_cross_time = df.iloc[lb]["date"].strftime("%H:%M")

                        break

                if macd_confirmed:
                    signal = "SELL"

            # ================= STORE RESULT =================
            if signal:

                candle_pct = round(
                    (candle_range / row["close"]) * 100,
                    2
                )

                result = {

                    "Stock": stock,

                    "Date": row["date"].strftime("%Y-%m-%d"),

                    "ST Flip Time": row["date"].strftime("%H:%M"),

                    "MACD Cross": macd_cross_time,

                    "Signal": signal,

                    "Close": round(row["close"], 2),

                    "CandleSize%": candle_pct,

                    "MACD": round(row["macd"], 3),

                    "SignalLine": round(
                        row["signal_line"],
                        3
                    ),

                    "ST1": row["st1"],

                    "ST2": row["st2"],
                }

                all_results.append(result)

    except Exception as e:

        print(f"❌ Error In {stock}: {e}")

# ================= FINAL RESULTS =================
results_df = pd.DataFrame(all_results)

print("\n================ BACKTEST RESULT ================\n")

if results_df.empty:

    print("❌ No Signals Found")

else:

    pd.set_option("display.max_rows", None)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", None)

    print(results_df.to_string(index=False))

    print(f"\n✅ Total Signals: {len(results_df)}")