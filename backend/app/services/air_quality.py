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
LOOKBACK_DAYS = 14

# XKDR is a periodically published archive, not a live feed, so "now" may be
# past the end of its data. We find the latest date it actually has and
# anchor every query to that date.
ANCHOR = {"date": None, "expires_at": 0}
ANCHOR_TTL = 3600
ANCHOR_FAILURE_TTL = 60
ANCHOR_LOCK = threading.Lock()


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


def _candidate_end_dates(today):
    """Today, then the last day of each of the previous 3 months."""
    candidates = [today]
    cursor = today.replace(day=1)

    for _ in range(3):
        last_day = cursor - timedelta(days=1)
        candidates.append(last_day)
        cursor = last_day.replace(day=1)

    return candidates


def _probe_latest_date(end_date, station_ids):
    """Latest date XKDR has data for in the 7 days up to end_date."""
    response = requests.get(
        f"{XKDR_BASE_URL}/measurements",
        headers={"Authorization": f"Bearer {API_KEY}"},
        params={
            "station": station_ids,
            "parameter": "PM2.5",
            "start": (end_date - timedelta(days=6)).strftime("%Y-%m-%d"),
            "end": end_date.strftime("%Y-%m-%d"),
            "agg": "daily",
            "format": "csv",
        },
        timeout=(5, 20),
    )
    response.raise_for_status()

    if not response.text.strip():
        return None

    df = pd.read_csv(StringIO(response.text))

    if df.empty or "period_start" not in df.columns:
        return None

    periods = pd.to_datetime(df["period_start"], errors="coerce").dropna()

    if periods.empty:
        return None

    return periods.max().date()


def get_data_anchor(stations=None):
    """
    Date of the newest data XKDR can return (IST), cached for an hour.
    Returns None if XKDR could not be queried at all.
    """
    if ANCHOR["date"] is not None and time.time() < ANCHOR["expires_at"]:
        return ANCHOR["date"]

    if ANCHOR["date"] is None and time.time() < ANCHOR["expires_at"]:
        return None

    with ANCHOR_LOCK:
        if ANCHOR["date"] is not None and time.time() < ANCHOR["expires_at"]:
            return ANCHOR["date"]

        if ANCHOR["date"] is None and time.time() < ANCHOR["expires_at"]:
            return None

        if not API_KEY:
            return None

        stations = stations or get_stations()
        station_ids = [item["station_id"] for item in stations]
        found = None

        for end_date in _candidate_end_dates(datetime.now(IST).date()):
            try:
                found = _probe_latest_date(end_date, station_ids)
            except Exception as exc:
                logger.warning(
                    "XKDR anchor probe failed: end=%s error=%s: %s",
                    end_date,
                    type(exc).__name__,
                    exc,
                )
                continue

            if found is not None:
                break

        ANCHOR["date"] = found
        ANCHOR["expires_at"] = time.time() + (
            ANCHOR_TTL if found else ANCHOR_FAILURE_TTL
        )

        if found:
            logger.info("XKDR data anchor date: %s", found)

        return found


def fetch_station_pollutant(station_id, pollutant, anchor=None):
    if not API_KEY:
        raise RuntimeError("XKDR API key is not configured.")

    end_date = anchor or datetime.now(IST).date()

    params = {
        "station": station_id,
        "parameter": pollutant,
        "start": (end_date - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d"),
        "end": end_date.strftime("%Y-%m-%d"),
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
    """
    Fetch all configured stations and both pollutants in one XKDR query.

    XKDR supports repeatable station and parameter filters. A single
    request avoids firing 12 independent requests at the provider and
    keeps the latest dashboard refresh predictable.
    """
    stations = get_stations()

    if not API_KEY:
        raise RuntimeError("XKDR API key is not configured.")

    now = datetime.now(IST)
    params = (
        [("station", station["station_id"]) for station in stations]
        + [("parameter", pollutant) for pollutant in POLLUTANTS]
        + [
            ("start", (now - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")),
            ("end", now.strftime("%Y-%m-%d")),
            ("agg", "hourly"),
            ("format", "csv"),
        ]
    )

    latest_by_pair = {}
    provider_error = None

    try:
        response = requests.get(
            f"{XKDR_BASE_URL.rstrip('/')}/measurements",
            headers={"Authorization": f"Bearer {API_KEY}"},
            params=params,
            timeout=(5, 45),
        )
        response.raise_for_status()

        if response.text.strip():
            df = pd.read_csv(StringIO(response.text))
            required = {
                "station_id", "parameter_name", "period_start", "mean"
            }

            if not required.issubset(df.columns):
                raise ValueError(
                    "Unexpected XKDR aggregate CSV columns: "
                    + ", ".join(map(str, df.columns))
                )

            df["station_id"] = df["station_id"].astype(str)
            df["parameter_name"] = df["parameter_name"].astype(str)
            df["period_start"] = pd.to_datetime(
                df["period_start"], errors="coerce"
            )
            df["mean"] = pd.to_numeric(df["mean"], errors="coerce")
            df = df.dropna(subset=["period_start", "mean"])
            df = df[df["mean"] >= 0]
            df = df.sort_values("period_start")

            for _, row in df.iterrows():
                key = (row["station_id"], row["parameter_name"])
                latest_by_pair[key] = row

    except Exception as exc:
        provider_error = f"{type(exc).__name__}: {exc}"
        logger.exception("XKDR batch latest-observations request failed.")

    results = []

    for station in stations:
        station_observations = {}

        for pollutant in POLLUTANTS:
            row = latest_by_pair.get((station["station_id"], pollutant))

            if row is None:
                station_observations[pollutant] = None
                continue

            timestamp = row["period_start"].to_pydatetime()

            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=IST)
            else:
                timestamp = timestamp.astimezone(IST)

            station_observations[pollutant] = {
                "pollutant": pollutant,
                "value": float(row["mean"]),
                "unit": "µg/m³",
                "observed_at": timestamp.isoformat(),
                "freshness": classify_freshness(timestamp),
                "source": "XKDR",
            }

        results.append({
            **station,
            "observations": station_observations,
        })

    has_values = any(
        value is not None
        for station in results
        for value in station["observations"].values()
    )

    return {
        "source": "XKDR",
        "retrieved_at": datetime.now(IST).isoformat(),
        "stations": results,
        "count": len(results),
        "data_status": "available" if has_values else "unavailable",
        "provider_error": provider_error,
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