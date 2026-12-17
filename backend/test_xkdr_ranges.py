
import requests
from app.config import API_KEY, XKDR_BASE_URL

url = f"{XKDR_BASE_URL.rstrip('/')}/measurements"

dates = [
    "2026-11-29",
    "2026-11-30",
    "2026-12-01",
    "2026-12-02",
]

for day in dates:
    params = {
        "station": "site_162",
        "parameter": "PM2.5",
        "start": day,
        "end": day,
        "agg": "hourly",
        "format": "csv",
    }

    try:
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {API_KEY}"},
            params=params,
            timeout=30,
        )

        body = response.text[:250].replace("\n", " ")

        print(f"\nDate: {day}")
        print("HTTP:", response.status_code)
        print("Response:", body)

    except requests.RequestException as exc:
        print(f"{day} | ERROR: {exc}")
