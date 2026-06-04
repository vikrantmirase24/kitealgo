import pandas as pd
from datetime import datetime, timedelta
from kiteconnect import KiteConnect

# ================= KITE CLIENT =================
from config import API_KEY, ACCESS_TOKEN

kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= STOCKS LIST (FROM IMAGES 1 TO 250) =================
STOCKS = [
    "CEATLTD",
    "CENTENKA",
    "DATAMATICS",
    "JSFB",
    "JUBLINGREA",
    "SWELECTES",
    "GMBREW",
    "MANORAMA",
    "SKIPPER",
    "GRSE",
    "UCAL",
    "SPANDANA",
    "JCHAC",
    "ROHLTD",
    "IFBIND",
    "TPLPLASTEH",
    "GICRE",
    "GRINFRA",
    "ADANIGREEN",
    "3IINFOLTD",
    "VETO",
    "TEXMOPIPES",
    "LINCOLN",
    "SURYODAY",
    "SASKEN",
    "SOTL",
    "RAMCOSYS-BE",
    "WEBELSOLAR",
    "BIGBLOC",
    "MINDTECK-BE",
    "PDMJE PAPER",
    "ITDC",
    "RITES",
    "ARIES",
    "ALPHAGEO",
    "LAMBODHARA",
    "KITEX",
    "ANDHRAPET",
    "INFOBEAN",
    "STOVE KRAFT",
    "ASALCBR",
    "RUCHIRA",
    "IDEAFORGE",
    "HERANBA",
    "AARTISURF-BE",
    "SUTLEJTEX",
    "BPL",
    "SHBAJKG",
    "RTNINDIA",
    "DONEAR",
    "TTKPRESTIG",
    "REFEX",
    "OAL",
    "MONTECARLO",
    "MOREPENLAB",
    "SRHHYPOLTD",
    "AVADHSUGAR",
    "SIRCA",
    "POWERMECH",
    "TTML-BE",
    "RADHIKAJWE",
    "WATER BASE",
    "SKMEGGPRODBE",
    "RSWM",
    "BOROLTD",
    "TATASTEEL",
    "LUPIN",
    "TBZ",
    "BCLIND",
    "MURUDCERA",
    "SHANTIGEAR",
    "ADFFOODS",
    "MVGJL",
    "CREATIVE",
    "SHIVATEX",
    "PRSMJOHNSN",
    "REPL",
    "DVL",
    "SALZERELEC",
    "TGVSL",
    "CLEAN",
    "BSL",
    "RAMCOIND",
    "ASTERDM",
    "JPOLYINVST",
    "KABRAEXTRU",
    "UNITED TEA",
    "RELINFRA-BE",
    "RPPINFRA",
    "APEX",
    "BALAMINES",
    "RVNL",
    "TECHNOE",
    "FINCABLES",
    "SAURASHCEM",
    "AARTIIND",
    "SHREEPUSHK",
    "VSTTILLERS",
    "PAKKA",
    "DENTAL",
    "THEINVEST",
    "PARAGMILK",
    "CHEMCON",
    "UFO",
    "OLAELEC",
    "HINDALCO",
    "LAURUSLABS",
    "AUROPHARMA",
    "ITC",
    "AMBUJACEM",
    "ADANIPORTS",
    "ICICIPRULI",
    "BSOFT",
    "TATA POWER",
    "GNFC",
    "VEDL",
    "IPCALAB",
    "PEL",
    "ACC",
    "VOLTAS",
    "INTELLECT",
    "IGL",
    "LUPIN",
    "UPL",
    "GLENMARK",
    "TECHM",
    "BIOCON",
    "CIPLA",
    "ADANIENT",
    "DELTA CORP",
    "JINDALSTEL",
    "LALPATHLAB",
    "ABFRL",
    "HINDPETRO",
    "RAMCOCEM",
    "BERGEPAINT",
    "ZEEL",
    "VETO",
    "NDTV-BE",
    "IFBIND",
    "CHOLAFIN",
    "ONGC",
    "M&M",
    "INFY",
    "IRCTC",
    "ASHOKLEY",
    "WIPRO",
    "ASIANPAINT",
    "BPCL",
    "TATA CONSUMA",
    "BHARTIARTL",
    "IEX",
    "TATA STEEL",
    "GAIL",
    "JSWSTEEL",
    "LICHSGFIN",
    "CHOLAFIN",
    "BEL",
    "BERGEPAINT",
    "TATA MOTORS",
    "DLF",
    "GRANULES",
    "BHARATFORG",
    "AARTIIND",
    "INDUSTOWER",
    "COAL INDIA",
    "NTPC",
    "HINDCOPPER",
    "TVSMOTOR",
    "HDFCLIFE",
    "TATA CHEM",
    "HINDUNILVR",
    "HCLTECH",
    "M&MFIN",
    "SBIN",
    "CONCOR",
    "ABFRL",
    "MFSL",
    "RVNL",
    "BOROLTD",
    "MAZDOCK",
    "HINDWAREAP",
    "MUTHOOTCAP",
    "SIRCA",
    "HNDFDS",
    "WABAG",
    "MAHABANK",
    "NMDC",
    "TDPOWERSYS",
    "SUZLON",
    "MOTILALOFS",
    "BAJAJHFL",
    "TEMBO-BE",
    "GREAVESCOT",
    "AVANTIFEED",
    "ARE&M",
    "SHAKTI PUMP",
    "WEBEL SOLAR",
    "CARTRADE",
    "HAL",
    "SMLISUZU",
    "YES BANK",
    "TRANSRAILL",
    "GUL POLY",
    "TEXMOPIPES",
    "TATA CONSUM",
    "RELIANCE",
    "GRASIM",
    "JSWSTEEL",
    "KOTAK BANK",
    "AFFLE",
    "TATA ELXSI",
    "SAILIFE",
    "RAJESHEXPO",
    "IKS",
    "UNIMECH-BE",
    "VENKEYS",
    "TVSELECT-BE",
    "NURECA",
    "BDL",
    "NFL",
    "MADRASFERT",
    "MAZDA",
    "MOBIKWIK",
    "MTARTECH",
    "THOMASCOOK",
    "JSFB",
    "FINEORG",
    "REFEX",
    "TITAGARH",
    "JUSTDIAL",
    "ANGELONE",
    "ATGL",
    "RAILTEL",
    "BAJAJHIND",
    "COCHINSHIP",
    "KRN",
    "NETWEB",
    "ASALCBR",
    "KALYANKJIL",
    "RCF",
    "AERO FLEX",
    "KFINTECH",
    "ATUL",
    "VIMTALABS",
    "PRUDENT",
    "LOKESH MACH",
    "CLEAN",
]

# ================= DYNAMIC LIVE SETTINGS =================
# Aaj ki date aur 200 din pehle tak ka data (EMA 50 ki perfect calculation ke liye)
today_date = datetime.today().strftime("%Y-%m-%d")
start_date = (datetime.today() - timedelta(days=200)).strftime("%Y-%m-%d")

# ================= INSTRUMENTS MAP =================
print("🔄 Fetching NSE instruments...")
instrument_dump = kite.instruments("NSE")
instrument_df = pd.DataFrame(instrument_dump)

token_map = {}
for stock in STOCKS:
    row = instrument_df[instrument_df["tradingsymbol"] == stock]
    if not row.empty:
        token_map[stock] = int(row.iloc[0]["instrument_token"])

watchlist = []

# ================= LIVE SCANNER ENGINE =================
print(f"\n⚡ Scanning stocks for today's close ({today_date})...")
for stock, token in token_map.items():
    try:
        # Live data fetch kar rahe hain aaj tak ka
        data = kite.historical_data(
            instrument_token=token,
            from_date=start_date,
            to_date=today_date,
            interval="day",
        )

        df = pd.DataFrame(data)
        if df.empty or len(df) < 55:
            continue

        # ================= EMAs CALCULATION =================
        df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()
        df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()

        # ================= LATEST ROW ONLY (TODAY'S CLOSE) =================
        # Hum loop nahi chalayenge, sirf sabse last row (-1) check karenge
        latest_row = df.iloc[-1]

        close = latest_row["close"]
        low = latest_row["low"]
        high = latest_row["high"]
        ema21 = latest_row["ema21"]
        ema50 = latest_row["ema50"]
        date_str = (
            latest_row["date"].strftime("%Y-%m-%d")
            if isinstance(latest_row["date"], datetime)
            else str(latest_row["date"])[:10]
        )

        signal = None
        distance_pct = ((close - ema21) / ema21) * 100

        # --- RULE 1: BUY WATCHLIST (Trend Up & Price taking Support near 21 EMA) ---
        if (ema21 > ema50) and (close >= ema21):
            if low <= (ema21 * 1.03) and distance_pct <= 3.0:
                signal = "BUY_ENTRY_TOMORROW"

        # --- RULE 2: SELL WATCHLIST (Trend Down & Price facing Resistance near 21 EMA) ---
        elif (ema21 < ema50) and (close <= ema21):
            if high >= (ema21 * 0.97) and abs(distance_pct) <= 3.0:
                signal = "SELL_ENTRY_TOMORROW"

        # ================= IF MATCHED, ADD TO WATCHLIST =================
        if signal:
            watchlist.append(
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

# ================= DISPLAY WATCHLIST =================
watchlist_df = pd.DataFrame(watchlist)

print("\n" + "=" * 85)
print("🎯 TOMORROW'S WATCHLIST: STOCKS NEAR 21 EMA (MAX 3%)")
print("=" * 85)

if watchlist_df.empty:
    print(f"❌ Today ({today_date}) no stocks closed near the 21 EMA within 3% range.")
else:
    # Signals ke according sort kar rahe hain taaki Buy aur Sell alag dikhein
    watchlist_df = watchlist_df.sort_values(by=["Signal", "Stock"])
    print(watchlist_df.to_string(index=False))
    print(f"\n✅ Total Stocks Selected for Tomorrow: {len(watchlist_df)}")
