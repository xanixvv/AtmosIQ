
from datetime import date, datetime
from zoneinfo import ZoneInfo
from io import StringIO

import pandas as pd
import requests

from app.config import API_KEY, XKDR_BASE_URL
from app.services.air_quality import classify_freshness

IST = ZoneInfo("Asia/Kolkata")
SUPPORTED_POLLUTANTS = {"PM2.5", "PM10"}


def fetch_station_history(
    station_id: str,
    pollutant: str,
    start_date: date,
    end_date: date,
):
    """Retrieve hourly historical observations from XKDR."""

    if not API_KEY:
        raise RuntimeError("XKDR API key is not configured.")

    pollutant = pollutant.upper()

    if pollutant not in SUPPORTED_POLLUTANTS:
        raise ValueError("Unsupported pollutant.")

    params = {
        "station": station_id,
        "parameter": pollutant,
        "start": start_date.isoformat(),
        "end": end_date.isoformat(),
        "agg": "hourly",
        "format": "csv",
    }

    response = requests.get(
        f"{XKDR_BASE_URL}/measurements",
        headers={"Authorization": f"Bearer {API_KEY}"},
        params=params,
        timeout=45,
    )
    try:
        response.raise_for_status()
    except requests.HTTPError:
        print("XKDR STATUS:", response.status_code)
        print("XKDR RESPONSE:", response.text[:1000])
        raise

    if not response.text.strip():
        return []

    df = pd.read_csv(StringIO(response.text))

    required_columns = {"period_start", "mean"}

    if not required_columns.issubset(df.columns):
        raise ValueError("Unexpected XKDR response format.")

    df["period_start"] = pd.to_datetime(
        df["period_start"], errors="coerce"
    )
    df["mean"] = pd.to_numeric(
        df["mean"], errors="coerce"
    )

    df = df.dropna(subset=["period_start", "mean"])
    df = df.sort_values("period_start")
    df = df.drop_duplicates(
        subset=["period_start"], keep="last"
    )

    observations = []

    for _, row in df.iterrows():
        timestamp = row["period_start"].to_pydatetime()

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=IST)
        else:
            timestamp = timestamp.astimezone(IST)

        observations.append({
            "observed_at": timestamp.isoformat(),
            "value": float(row["mean"]),
            "unit": "µg/m³",
            "freshness": classify_freshness(timestamp),
        })

    return observations
