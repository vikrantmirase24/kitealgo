import threading
import time
from datetime import datetime
from kiteconnect import KiteConnect

from config import API_KEY, ACCESS_TOKEN

# ================= IMPORT STRATEGIES =================
from r1_strategy import run_r1_live
from r2_strategy import run_r2_live
from r3_strategy import run_r3_live

# ================= KITE CLIENT =================
kite = KiteConnect(api_key=API_KEY)
kite.set_access_token(ACCESS_TOKEN)

# ================= AUTH CHECK =================
try:

    profile = kite.profile()

    print(
        f"\n👋 Welcome "
        f"{profile.get('user_name', 'Trader')}"
    )

    print("✅ Authentication Successful\n")

except Exception as e:

    print(f"❌ Authentication Failed: {e}")
    exit()

print("=" * 60)
print("⚡ MASTER CONTROL STARTED ⚡")
print("=" * 60)


# ================= MARKET TIME CHECK =================
def check_market_time():

    now = datetime.now()

    # Monday-Friday only
    if now.weekday() > 4:
        return False

    # Market Start Time
    start_time = now.replace(
        hour=9,
        minute=15,
        second=0,
        microsecond=0
    )

    # Strategy Stop Time (3:00 PM)
    end_time = now.replace(
        hour=15,
        minute=0,
        second=0,
        microsecond=0
    )

    return start_time <= now <= end_time


# ================= THREAD CREATOR =================
def start_thread(name, target_function):

    thread = threading.Thread(
        target=target_function,
        args=(kite,),
        name=name
    )

    thread.daemon = True

    thread.start()

    print(f"✅ {name} Started")

    return thread


# ================= MAIN LOOP =================
if __name__ == "__main__":

    print("------------------------------------------")
    print("🤖 MASTER MULTITHREADED SCANNER ACTIVE")
    print("------------------------------------------")

    # ================= MARKET CLOSED CHECK =================
    if not check_market_time():

        current_time = datetime.now().strftime("%H:%M:%S")

        print("\n------------------------------------------")
        print(f"⛔ Market Closed [{current_time}]")
        print("📉 Strategy valid only till 3:00 PM")
        print("------------------------------------------")

        print("👋 Program Exited Successfully")

        exit()

    try:

        print(
            f"\n--- 🛰️ Parallel Cycle Start: "
            f"{datetime.now().strftime('%H:%M:%S')} ---"
        )

        # ================= START ALL STRATEGIES =================
        r1_thread = start_thread(
            "R1_THREAD",
            run_r1_live
        )

        r2_thread = start_thread(
            "R2_THREAD",
            run_r2_live
        )

        r3_thread = start_thread(
            "R3_THREAD",
            run_r3_live
        )

        print("\n🚀 ALL STRATEGIES RUNNING LIVE...\n")

        # ================= MAIN MONITOR LOOP =================
        while True:

            # Stop after 3 PM
            if not check_market_time():

                current_time = datetime.now().strftime("%H:%M:%S")

                print("\n------------------------------------------")
                print(f"⛔ Market Closed [{current_time}]")
                print("📉 Strategy valid only till 3:00 PM")
                print("------------------------------------------")

                break

            print(
                f"📡 Scanner Active... "
                f"[{datetime.now().strftime('%H:%M:%S')}]"
            )

            time.sleep(30)

    except Exception as e:

        print(f"\n❌ Master Error: {e}")

    print("👋 Program Exited Successfully")