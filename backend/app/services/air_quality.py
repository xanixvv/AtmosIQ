
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
import time

import pandas as pd
import requests

from app.config import (
    API_KEY,
    XKDR_BASE_URL,
    STATION_FILE,
    FRESH_HOURS,
    DELAYED_HOURS,
)

IST = ZoneInfo("Asia/Kolkata")
POLLUTANTS = ["PM2.5", "PM10"]

CACHE = {"data": None, "expires_at": 0}
CACHE_DURATION = 300


def get_stations():
    if not STATION_FILE.exists():
        raise FileNotFoundError("Station coordinates file is missing.")

    df = pd.read_csv(STATION_FILE)
    stations = []

    for _, row in df.iterrows():
        stations.append({
            "station_id": str(row["station_id"]),
            "station_name": str(row["station_name"]),
            "city": str(row["city_name"]),
            "state": str(row["state_name"]),
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
        })

    return stations


def classify_freshness(timestamp):
    now = datetime.now(IST)

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=IST)
    else:
        timestamp = timestamp.astimezone(IST)

    age_hours = (now - timestamp).total_seconds() / 3600

    if age_hours < 0:
        return "unknown"
    if age_hours <= FRESH_HOURS:
        return "fresh"
    if age_hours <= DELAYED_HOURS:
        return "delayed"

    return "stale"


def fetch_station_pollutant(station_id, pollutant):
    if not API_KEY:
        raise RuntimeError("XKDR API key is not configured.")

    now = datetime.now(IST)

    params = {
        "station": station_id,
        "parameter": pollutant,
        "start": (now - timedelta(days=45)).strftime("%Y-%m-%d"),
        "end": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
        "agg": "hourly",
        "format": "csv",
    }

    response = requests.get(
        f"{XKDR_BASE_URL}/measurements",
        headers={"Authorization": f"Bearer {API_KEY}"},
        params=params,
        timeout=35,
    )
    response.raise_for_status()

    if not response.text.strip():
        return None

    df = pd.read_csv(StringIO(response.text))

    if df.empty or not {"period_start", "mean"}.issubset(df.columns):
        return None

    df["period_start"] = pd.to_datetime(
        df["period_start"], errors="coerce"
    )
    df["mean"] = pd.to_numeric(df["mean"], errors="coerce")
    df = df.dropna(subset=["period_start", "mean"])

    if df.empty:
        return None

    latest = df.sort_values("period_start").iloc[-1]
    timestamp = latest["period_start"].to_pydatetime()

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=IST)

    return {
        "pollutant": pollutant,
        "value": float(latest["mean"]),
        "unit": "µg/m³",
        "observed_at": timestamp.isoformat(),
        "freshness": classify_freshness(timestamp),
        "records_returned": int(len(df)),
        "source": "XKDR",
    }


def fetch_all_latest(force_refresh=False):
    if (
        not force_refresh
        and CACHE["data"] is not None
        and time.time() < CACHE["expires_at"]
    ):
        return CACHE["data"]

    stations = get_stations()

    def fetch_one(item):
        station, pollutant = item
        try:
            return fetch_station_pollutant(
                station["station_id"], pollutant
            )
        except Exception:
            return {
                "pollutant": pollutant,
                "error": "Unable to retrieve this observation.",
                "value": None,
                "source": "XKDR",
            }

    tasks = [
        (station, pollutant)
        for station in stations
        for pollutant in POLLUTANTS
    ]

    with ThreadPoolExecutor(max_workers=4) as executor:
        observations = list(executor.map(fetch_one, tasks))

    results = []

    for index, station in enumerate(stations):
        start = index * len(POLLUTANTS)
        station_observations = {
            pollutant: observations[start + offset]
            for offset, pollutant in enumerate(POLLUTANTS)
        }

        results.append({
            **station,
            "observations": station_observations,
        })

    result = {
        "source": "XKDR",
        "retrieved_at": datetime.now(IST).isoformat(),
        "stations": results,
        "count": len(results),
    }

    CACHE["data"] = result
    CACHE["expires_at"] = time.time() + CACHE_DURATION

    return result
