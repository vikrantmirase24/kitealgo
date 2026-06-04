import time
from datetime import datetime
from kiteconnect import KiteConnect
import pandas as pd

# ================= KITE CLIENT =================
from config import API_KEY, ACCESS_TOKEN

kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= ALL STOCKS LIST =================
STOCKS = [
    "CEATLTD", "CENTENKA", "DATAMATICS", "JSFB", "JUBLINGREA", "SWELECTES", "GMBREW", 
    "MANORAMA", "SKIPPER", "GRSE", "UCAL", "SPANDANA", "JCHAC", "ROHLTD", "IFBIND", 
    "TPLPLASTEH", "GICRE", "GRINFRA", "ADANIGREEN", "3IINFOLTD", "VETO", "LINCOLN", 
    "SURYODAY", "SASKEN", "SOTL", "RAMCOSYS-BE", "WEBELSOLAR", "BIGBLOC", "MINDTECK-BE", 
    "PDMJE PAPER", "ITDC", "RITES", "ARIES", "ALPHAGEO", "LAMBODHARA", "KITEX", 
    "ANDHRAPET", "INFOBEAN", "STOVE KRAFT", "ASALCBR", "RUCHIRA", "IDEAFORGE", 
    "HERANBA", "AARTISURF-BE", "SUTLEJTEX", "BPL", "SHBAJKG", "RTNINDIA", "DONEAR", 
    "TTKPRESTIG", "REFEX", "OAL", "MONTECARLO", "MOREPENLAB", "SRHHYPOLTD", "AVADHSUGAR", 
    "SIRCA", "POWERMECH", "TTML-BE", "RADHIKAJWE", "WATER BASE", "SKMEGGPRODBE", 
    "RSWM", "BOROLTD", "TATASTEEL", "LUPIN", "TBZ", "BCLIND", "MURUDCERA", "SHANTIGEAR", 
    "ADFFOODS", "MVGJL", "CREATIVE", "SHIVATEX", "PRSMJOHNSN", "REPL", "DVL", 
    "SALZERELEC", "TGVSL", "CLEAN", "BSL", "RAMCOIND", "ASTERDM", "JPOLYINVST", 
    "KABRAEXTRU", "UNITED TEA", "RELINFRA-BE", "RPPINFRA", "APEX", "BALAMINES", 
    "RVNL", "TECHNOE", "FINCABLES", "SAURASHCEM", "AARTIIND", "SHREEPUSHK", 
    "VSTTILLERS", "PAKKA", "DENTAL", "THEINVEST", "PARAGMILK", "CHEMCON", "UFO", 
    "OLAELEC", "HINDALCO", "LAURUSLABS", "AUROPHARMA", "ITC", "AMBUJACEM", 
    "ADANIPORTS", "ICICIPRULI", "BSOFT", "TATA POWER", "GNFC", "VEDL", "IPCALAB", 
    "PEL", "ACC", "VOLTAS", "INTELLECT", "IGL", "UPL", "GLENMARK", "TECHM", 
    "BIOCON", "CIPLA", "ADANIENT", "DELTA CORP", "JINDALSTEL", "LALPATHLAB", 
    "ABFRL", "HINDPETRO", "RAMCOCEM", "BERGEPAINT", "ZEEL", "NDTV-BE", "CHOLAFIN", 
    "ONGC", "M&M", "INFY", "IRCTC", "ASHOKLEY", "WIPRO", "ASIANPAINT", "BPCL", 
    "TATA CONSUMA", "BHARTIARTL", "IEX", "TATA STEEL", "GAIL", "JSWSTEEL", 
    "LICHSGFIN", "BEL", "TATA MOTORS", "DLF", "GRANULES", "BHARATFORG", 
    "INDUSTOWER", "COAL INDIA", "NTPC", "HINDCOPPER", "TVSMOTOR", "HDFCLIFE", 
    "TATA CHEM", "HINDUNILVR", "HCLTECH", "M&MFIN", "SBIN", "CONCOR", "MFSL", 
    "MAZDOCK", "HINDWAREAP", "MUTHOOTCAP", "HNDFDS", "WABAG", "MAHABANK", 
    "NMDC", "TDPOWERSYS", "SUZLON", "MOTILALOFS", "BAJAJHFL", "TEMBO-BE", 
    "GREAVESCOT", "AVANTIFEED", "ARE&M", "SHAKTI PUMP", "WEBEL SOLAR", 
    "CARTRADE", "HAL", "SMLISUZU", "YES BANK", "TRANSRAILL", "GUL POLY", 
    "TEXMOPIPES", "TATA CONSUM", "RELIANCE", "GRASIM", "KOTAK BANK", "AFFLE", 
    "TATA ELXSI", "SAILIFE", "RAJESHEXPO", "IKS", "UNIMECH-BE", "VENKEYS", 
    "TVSELECT-BE", "NURECA", "BDL", "NFL", "MADRASFERT", "MAZDA", "MOBIKWIK", 
    "MTARTECH", "THOMASCOOK", "FINEORG", "TITAGARH", "JUSTDIAL", "ANGELONE", 
    "ATGL", "RAILTEL", "BAJAJHIND", "COCHINSHIP", "KRN", "NETWEB", "KALYANKJIL", 
    "RCF", "AERO FLEX", "KFINTECH", "ATUL", "VIMTALABS", "PRUDENT", "LOKESH MACH", 
    "CLEAN"
]

# ================= DATE CONFIGURATION =================
# EMA calculation ke liye 3-4 mahine purani date (HUMEIN ISSE CHEDNA NAHI HAI)
FETCH_FROM_DATE = "2026-01-01"  
FETCH_TO_DATE   = "2026-06-03"

# 🎯 APNI PASAND KI DATE RANGE YAHAN DALEIN (DATE-TO-DATE FILTER)
SCAN_FROM_DATE  = "2026-05-01"
SCAN_TO_DATE    = "2026-06-03"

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
total_stocks = len(token_map)
print(f"🚀 Scanning started for {total_stocks} valid stocks...")

# ================= SCANNER ENGINE =================
for idx, (stock, token) in enumerate(token_map.items(), 1):
    try:
        # Rate limit se bachne ke liye delay
        time.sleep(0.25)

        if idx % 20 == 0 or idx == total_stocks:
            print(f"⏳ Scanned {idx}/{total_stocks} stocks...")

        # Data fetch hum broad range (FETCH_FROM_DATE) se karenge taaki EMA-50 ready ho jaye
        data = kite.historical_data(
            instrument_token=token,
            from_date=FETCH_FROM_DATE,
            to_date=FETCH_TO_DATE,
            interval="day",
        )

        df = pd.DataFrame(data)

        if df.empty or len(df) < 55:
            continue

        # ================= EMAs CALCULATION =================
        df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()
        df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()

        # Strings ko datetime objects me convert kar rahe hain comparison ke liye
        scan_start = datetime.strptime(SCAN_FROM_DATE, "%Y-%m-%d").date()
        scan_end = datetime.strptime(SCAN_TO_DATE, "%Y-%m-%d").date()

        # ================= SIGNAL SCANNING =================
        for i in range(50, len(df)):
            row = df.iloc[i]
            
            # Row ki current date nikalein
            row_date = row["date"].date() if isinstance(row["date"], datetime) else pd.to_datetime(row["date"]).date()

            # 🎯 DATE-TO-DATE FILTER: Agar candle hamari desired range me nahi hai toh check mat karo
            if not (scan_start <= row_date <= scan_end):
                continue

            close = row["close"]
            low = row["low"]
            high = row["high"]
            ema21 = row["ema21"]
            ema50 = row["ema50"]
            date_str = row_date.strftime("%Y-%m-%d")

            signal = None
            distance_pct = ((close - ema21) / ema21) * 100

            # --- RULE 1: BUY PULLBACK ---
            if (ema21 > ema50) and (close >= ema21):
                if low <= (ema21 * 1.03) and distance_pct <= 3.0:
                    signal = "BUY_PULLBACK"

            # --- RULE 2: SELL PULLBACK ---
            elif (ema21 < ema50) and (close <= ema21):
                if high >= (ema21 * 0.97) and abs(distance_pct) <= 3.0:
                    signal = "SELL_PULLBACK"

            # ================= STORE MATCHING SIGNALS =================
            if signal:
                results.append(
                    {
                        "Stock": stock,
                        "Date": date_str,
                        "Signal": signal,
                        "Close": round(close, 2),
                        "EMA21": round(ema21, 2),
                        "EMA50": round(ema50, 2),
                        "Distance%": round(distance_pct, 2),
                    }
                )

    except Exception as e:
        print(f"❌ Error scanning {stock}: {e}")

# ================= DISPLAY OUTPUT =================
results_df = pd.DataFrame(results)

print("\n" + "=" * 80)
print(f"📈 STRATIFIED 21 EMA PULLBACK SCANNER ({SCAN_FROM_DATE} TO {SCAN_TO_DATE})")
print("=" * 80)

if results_df.empty:
    print(f"❌ No signals found between {SCAN_FROM_DATE} and {SCAN_TO_DATE}.")
else:
    results_df = results_df.sort_values(by=["Date", "Stock"])
    print(results_df.to_string(index=False))
    print(f"\n✅ Total Valid Signals: {len(results_df)}")