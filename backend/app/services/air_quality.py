from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from io import StringIO
import logging
import time
import threading
from concurrent.futures import ThreadPoolExecutor, wait

import pandas as pd
import requests

from app.config import (
    API_KEY,
    XKDR_BASE_URL,
    STATION_FILE,
    FRESH_HOURS,
    DELAYED_HOURS,
)

logger = logging.getLogger("atmosiq.air_quality")

IST = ZoneInfo("Asia/Kolkata")
POLLUTANTS = ["PM2.5", "PM10"]

CACHE = {"data": None, "expires_at": 0}
CACHE_DURATION = 300
FAILURE_CACHE_DURATION = 30
FETCH_LOCK = threading.Lock()
MAX_WORKERS = 6
OVERALL_DEADLINE_SECONDS = 40
LOOKBACK_DAYS = 7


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
        "start": (now - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d"),
        "end": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
        "agg": "hourly",
        "format": "csv",
    }

    response = requests.get(
        f"{XKDR_BASE_URL}/measurements",
        headers={"Authorization": f"Bearer {API_KEY}"},
        params=params,
        timeout=(5, 25),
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


def _timeout_placeholder(pollutant):
    # The frontend expects a missing reading to be null, not an object.
    return None


def _fetch_all_latest_uncached():
    stations = get_stations()

    def fetch_one(item):
        station, pollutant = item
        try:
            return fetch_station_pollutant(
                station["station_id"], pollutant
            )
        except Exception as exc:
            logger.warning(
                "XKDR latest failed: station=%s pollutant=%s error=%s: %s",
                station["station_id"],
                pollutant,
                type(exc).__name__,
                exc,
            )
            return None

    tasks = [
        (station, pollutant)
        for station in stations
        for pollutant in POLLUTANTS
    ]

    # Run provider calls in parallel, with a hard overall deadline so the
    # request always finishes before Render's proxy gives up.
    pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    futures = [pool.submit(fetch_one, item) for item in tasks]
    wait(futures, timeout=OVERALL_DEADLINE_SECONDS)

    observations = []

    for future, (_, pollutant) in zip(futures, tasks):
        if future.done():
            observations.append(future.result())
        else:
            observations.append(_timeout_placeholder(pollutant))

    pool.shutdown(wait=False, cancel_futures=True)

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

    return {
        "source": "XKDR",
        "retrieved_at": datetime.now(IST).isoformat(),
        "stations": results,
        "count": len(results),
    }


def _has_any_value(result):
    return any(
        obs is not None
        for station in result["stations"]
        for obs in station["observations"].values()
    )


def fetch_all_latest(force_refresh=False):
    def cached():
        if (
            not force_refresh
            and CACHE["data"] is not None
            and time.time() < CACHE["expires_at"]
        ):
            return CACHE["data"]
        return None

    hit = cached()
    if hit is not None:
        return hit

    # Single-flight: concurrent callers wait for one fetch, then reuse it.
    with FETCH_LOCK:
        hit = cached()
        if hit is not None:
            return hit

        result = _fetch_all_latest_uncached()

        # Do not pin a fully failed fetch in the cache for 5 minutes.
        duration = (
            CACHE_DURATION
            if _has_any_value(result)
            else FAILURE_CACHE_DURATION
        )

        CACHE["data"] = result
        CACHE["expires_at"] = time.time() + duration

        return result