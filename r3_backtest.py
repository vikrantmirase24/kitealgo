import pandas as pd
import numpy as np
from datetime import datetime
from kiteconnect import KiteConnect

from config import API_KEY, ACCESS_TOKEN

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= SETTINGS =================
STOCK = "JSFB"

FROM_DATE = "2026-05-01"
TO_DATE = "2026-05-18"

# ================= GET INSTRUMENT TOKEN =================
print("🔄 Fetching Instrument Token...")

instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

row = instrument_df[instrument_df["tradingsymbol"] == STOCK]

if row.empty:
    print(f"❌ Instrument token not found for {STOCK}")
    exit()

TOKEN = int(row.iloc[0]["instrument_token"])

# ================= FETCH HISTORICAL DATA =================

data = kite.historical_data(
    instrument_token=TOKEN,
    from_date=FROM_DATE,
    to_date=TO_DATE,
    interval="minute",
)

df = pd.DataFrame(data)

if df.empty:
    print("❌ No data found")
    exit()

df["time"] = df["date"].apply(lambda x: int(x.timestamp()))


# ================= INDICATORS =================
def calculate_indicators(df):
    # MACD Calculation
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=24, adjust=False).mean()

    df["macd"] = exp1 - exp2  # Black Line
    df["signal_line"] = df["macd"].ewm(span=6, adjust=False).mean()  # Red Line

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


# ================= APPLY INDICATORS =================
df = calculate_indicators(df)

# ================= BACKTEST ENGINE =================
results = []

for i in range(30, len(df)):

    row = df.iloc[i]
    prev = df.iloc[i - 1]

    dt_obj = row["date"]

    # ================= TIME FILTER (09:25 to 15:00) =================
    curr_time = dt_obj.time()

    start_limit = datetime.strptime("09:25", "%H:%M").time()
    end_limit = datetime.strptime("15:00", "%H:%M").time()

    if not (start_limit <= curr_time <= end_limit):
        continue

    # ================= CANDLE SIZE FILTER (<= 1%) =================
    candle_range = row["high"] - row["low"]
    one_percent_val = row["close"] * 0.01

    if candle_range > one_percent_val:
        continue

    # ================= ST FLIP =================
    st_buy_flip = (row["st1"] == 1 and row["st2"] == 1) and (
        prev["st1"] == -1 or prev["st2"] == -1
    )

    st_sell_flip = (row["st1"] == -1 and row["st2"] == -1) and (
        prev["st1"] == 1 or prev["st2"] == 1
    )

    signal = None
    crossover_time = None
    crossover_red_val = None

    # ================= R3 BUY CHECK (4-Candle Window) =================
    if st_buy_flip:
        macd_confirmed = False

        # Lookback loop for crossover validation
        for lb in range(i - 3, i + 1):
            if lb <= 0 or lb >= len(df):
                continue

            c_red = df["signal_line"].iloc[lb]
            p_red = df["signal_line"].iloc[lb - 1]
            c_black = df["macd"].iloc[lb]
            p_black = df["macd"].iloc[lb - 1]

            # Crossover check: Black crosses ABOVE Red
            is_crossover = (p_black <= p_red and c_black > c_red) or (
                p_black < p_red and c_black >= c_red
            )

            if is_crossover and (0 < c_red <= 0.80):
                macd_confirmed = True
                crossover_time = df["date"].iloc[lb].strftime("%H:%M")
                crossover_red_val = round(c_red, 3)
                break

        if macd_confirmed:
            signal = "BUY"

    # ================= R3 SELL CHECK (4-Candle Window) =================
    elif st_sell_flip:
        macd_confirmed = False

        # Lookback loop for crossover validation
        for lb in range(i - 3, i + 1):
            if lb <= 0 or lb >= len(df):
                continue

            c_red = df["signal_line"].iloc[lb]
            p_red = df["signal_line"].iloc[lb - 1]
            c_black = df["macd"].iloc[lb]
            p_black = df["macd"].iloc[lb - 1]

            # Crossover check: Black crosses BELOW Red
            is_crossover = (p_black >= p_red and c_black < c_red) or (
                p_black > p_red and c_black >= c_red
            )

            if is_crossover and (-0.80 <= c_red < 0):
                macd_confirmed = True
                crossover_time = df["date"].iloc[lb].strftime("%H:%M")
                crossover_red_val = round(c_red, 3)
                break

        if macd_confirmed:
            signal = "SELL"

    # ================= STORE RESULT =================
    if signal:

        candle_pct = round((candle_range / row["close"]) * 100, 2)

        result = {
            "Date": row["date"].strftime("%Y-%m-%d"),
            "ST_Flip_Time": row["date"].strftime("%H:%M"),
            "Signal": signal,
            "CandleSize%": candle_pct,
            "Cross_Time": crossover_time,  # Naya Column: Jab actual cross hua
            "Cross_Val(Red)": crossover_red_val,  # Naya Column: Crossover point ki value
        }

        results.append(result)


# ================= RESULTS PRINT =================
results_df = pd.DataFrame(results)

print("\n================ R3 BACKTEST RESULT ================\n")

if results_df.empty:
    print("❌ No R3 Signals Found")

else:
    # Full Table Print Configuration
    pd.set_option("display.max_rows", None)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", None)

    print(results_df.to_string(index=False))
    print(f"\n✅ Total R3 Signals: {len(results_df)}")
