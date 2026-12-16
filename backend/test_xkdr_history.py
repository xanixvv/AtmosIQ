
import requests
import pandas as pd
from io import StringIO

from app.config import API_KEY, XKDR_BASE_URL

url = f"{XKDR_BASE_URL}/measurements"

params = {
    "station": "site_162",
    "parameter": "PM2.5",
    "start": "2026-11-01",
    "end": "2026-11-21",
    "agg": "hourly",
    "format": "csv",
}

response = requests.get(
    url,
    headers={"Authorization": f"Bearer {API_KEY}"},
    params=params,
    timeout=45,
)

print("STATUS:", response.status_code)
response.raise_for_status()

df = pd.read_csv(StringIO(response.text))

if df.empty:
    print("NO MEASUREMENTS RETURNED")
else:
    df["period_start"] = pd.to_datetime(
        df["period_start"], errors="coerce"
    )

    print("TOTAL RECORDS:", len(df))
    print("FIRST TIMESTAMP:", df["period_start"].min())
    print("LATEST TIMESTAMP:", df["period_start"].max())
    print("\nLAST 5 RECORDS:")
    print(df.tail(5).to_string(index=False))
