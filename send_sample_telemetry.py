"""Send one sample telemetry record to the local Solar Tracker API."""
import requests

BASE_URL = "http://127.0.0.1:5000"
EMAIL = "user@solar.test"
PASSWORD = "User@123"
PANEL_ID = 1

with requests.Session() as client:
    login = client.post(
        f"{BASE_URL}/login",
        data={"email": EMAIL, "password": PASSWORD},
        allow_redirects=True,
        timeout=10,
    )
    if login.status_code != 200:
        raise SystemExit(f"Login failed: HTTP {login.status_code}")

    payload = {
        "panel_id": PANEL_ID,
        "voltage": 36.5,
        "current": 5.2,
        "temperature": 42.0,
        "energy_generated": 8.4,
        "energy_consumed": 5.2,
        "battery_charge": 78
    }
    response = client.post(f"{BASE_URL}/api/telemetry", json=payload, timeout=10)
    print("HTTP", response.status_code)
    print(response.json())
