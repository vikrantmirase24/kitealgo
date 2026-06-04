import os
import re
from kiteconnect import KiteConnect
from dotenv import load_dotenv

# ================= LOAD ENV =================
load_dotenv()

API_KEY = os.getenv("API_KEY")
API_SECRET = os.getenv("API_SECRET")

# ================= KITE =================
kite = KiteConnect(api_key=API_KEY)

# ================= LOGIN URL =================
print("\n🔗 Open this URL in browser:\n")
print(kite.login_url())

# ================= REQUEST TOKEN INPUT =================
request_token = input("\n📥 Paste request_token here: ").strip()

try:

    # ================= GENERATE SESSION =================
    data = kite.generate_session(
        request_token,
        api_secret=API_SECRET
    )

    access_token = data["access_token"]

    print("\n✅ ACCESS TOKEN GENERATED")
    print(access_token)

    # ================= SAVE TO .ENV =================
    env_path = ".env"

    if os.path.exists(env_path):

        with open(env_path, "r") as file:
            env_data = file.read()

    else:
        env_data = ""

    # Replace old token
    if "ACCESS_TOKEN=" in env_data:

        env_data = re.sub(
            r"ACCESS_TOKEN=.*",
            f"ACCESS_TOKEN={access_token}",
            env_data
        )

    else:
        env_data += f"\nACCESS_TOKEN={access_token}"

    # Save updated env
    with open(env_path, "w") as file:
        file.write(env_data)

    print("\n💾 ACCESS TOKEN SAVED TO .env ✅")

except Exception as e:

    print("\n❌ ERROR:")
    print(e)