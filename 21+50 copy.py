import pandas as pd
from datetime import datetime
from kiteconnect import KiteConnect

# ================= KITE CLIENT =================
from config import API_KEY, ACCESS_TOKEN

kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= 20 STOCKS LIST =================
STOCKS = [
    # "FINCABLES",
    # "SKIPPER",
    "SUNPHARMA",
    # "TATASTEEL",
    # "NTPC",
    # "RELIANCE",
    # "TCS",
    # "INFY",
    # "HDFCBANK",
    # "ICICIBANK",
    # "SBIN",
    # "BHARTIARTL",
    # "ITC",
    # "TATAMOTORS",
    # "LTIM",
    # "WIPRO",
    # "MARUTI",
    # "POWERGRID",
    # "TITAN",
    # "COALINDIA",
]

# ================= SETTINGS =================
FROM_DATE = "2025-11-01"
TO_DATE = "2026-05-23"

# ================= INSTRUMENTS MAP =================
print("🔄 Fetching instruments...")
instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

token_map = {}
for stock in STOCKS:
    row = instrument_df[instrument_df["tradingsymbol"] == stock]
    if not row.empty:
        token_map[stock] = int(row.iloc[0]["instrument_token"])

results = []

# ================= SCANNER ENGINE =================
for stock, token in token_map.items():
    try:
        data = kite.historical_data(
            instrument_token=token, from_date=FROM_DATE, to_date=TO_DATE, interval="day"
        )

        df = pd.DataFrame(data)
        if df.empty or len(df) < 55:
            continue

        # ================= EMAs CALCULATION =================
        df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()
        df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()

        # ================= SIGNAL SCANNING =================
        for i in range(50, len(df)):
            row = df.iloc[i]

            close = row["close"]
            low = row["low"]
            high = row["high"]
            ema21 = row["ema21"]
            ema50 = row["ema50"]
            date_str = (
                row["date"].strftime("%Y-%m-%d")
                if isinstance(row["date"], datetime)
                else str(row["date"])[:10]
            )

            signal = None

            # Line se absolute gap percentage mein
            distance_pct = (abs(close - ema21) / ema21) * 100

            # Candle ka high/low area 21 EMA line ke paas touch hona chahiye
            is_touching_ema21 = (low <= (ema21 * 1.01)) and (high >= (ema21 * 0.99))

            if is_touching_ema21 and distance_pct <= 3.0:

                # --- RULE 1: PURE BUY PULLBACK ---
                # Major Trend Up (21 > 50) AUR Price short-term support lekar 21 EMA ke UPAR close hua
                if (ema21 > ema50) and (close >= ema21):
                    signal = "BUY_PULLBACK"

                # --- RULE 2: PURE SELL PULLBACK ---
                # Major Trend Down (21 < 50) AUR Price short-term resistance lekar 21 EMA ke NEECHE close hua
                elif (ema21 < ema50) and (close <= ema21):
                    signal = "SELL_PULLBACK"

                # Note: Agar trend up hai par close niche ho gaya (jaise Sunpharma/TataSteel), toh skip ho jayega.

            # ================= STORE MATCHING SIGNALS =================
            if signal:
                display_distance = ((close - ema21) / ema21) * 100

                results.append(
                    {
                        "Stock": stock,
                        "Date": date_str,
                        "Signal": signal,
                        "Close": round(close, 2),
                        "EMA21": round(ema21, 2),
                        "EMA50": round(ema50, 2),
                        "Distance%": round(display_distance, 2),
                    }
                )

    except Exception as e:
        print(f"❌ Error scanning {stock}: {e}")

# ================= DISPLAY OUTPUT =================
results_df = pd.DataFrame(results)

print("\n" + "=" * 80)
print("📈 STRATIFIED 21 EMA PULLBACK SCANNER (TREND + CLOSE ALIGNED)")
print("=" * 80)

if results_df.empty:
    print("❌ No signals found matching the strict alignment criteria.")
else:
    results_df = results_df.sort_values(by=["Date", "Stock"])
    print(results_df.to_string(index=False))
    print(f"\n✅ Total Valid Signals: {len(results_df)}")
