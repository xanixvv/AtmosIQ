import logging
import time

from datetime import date
from io import StringIO
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from app.config import API_KEY, XKDR_BASE_URL
from app.services.air_quality import classify_freshness


logger = logging.getLogger("atmosiq.history")

IST = ZoneInfo("Asia/Kolkata")

SUPPORTED_POLLUTANTS = {"PM2.5", "PM10"}

MAX_RETRIES = 2
REQUEST_TIMEOUT = (5, 25)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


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
        raise ValueError(
            f"Unsupported pollutant: {pollutant}"
        )

    if start_date > end_date:
        raise ValueError(
            "History start date cannot be after end date."
        )

    params = {
        "station": station_id,
        "parameter": pollutant,
        "start": start_date.isoformat(),
        "end": end_date.isoformat(),
        "agg": "hourly",
        "format": "csv",
    }

    url = f"{XKDR_BASE_URL.rstrip('/')}/measurements"

    response = None

    # Retry temporary provider and network failures.
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(
                url,
                headers={
                    "Authorization": f"Bearer {API_KEY}"
                },
                params=params,
                timeout=REQUEST_TIMEOUT,
            )

            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < MAX_RETRIES
            ):
                logger.warning(
                    "XKDR temporary HTTP error: "
                    "station=%s pollutant=%s status=%s "
                    "attempt=%s/%s",
                    station_id,
                    pollutant,
                    response.status_code,
                    attempt,
                    MAX_RETRIES,
                )

                time.sleep(2 ** attempt)
                continue

            response.raise_for_status()
            break

        except requests.RequestException as exc:
            if attempt >= MAX_RETRIES:
                logger.exception(
                    "XKDR history request failed after retries: "
                    "station=%s pollutant=%s",
                    station_id,
                    pollutant,
                )
                raise

            logger.warning(
                "XKDR request failed; retrying: "
                "station=%s pollutant=%s attempt=%s/%s error=%s",
                station_id,
                pollutant,
                attempt,
                MAX_RETRIES,
                exc,
            )

            time.sleep(2 ** attempt)

    if response is None:
        raise RuntimeError(
            "XKDR did not return a response."
        )

    if not response.text.strip():
        logger.info(
            "XKDR returned empty history: "
            "station=%s pollutant=%s",
            station_id,
            pollutant,
        )
        return []

    try:
        df = pd.read_csv(StringIO(response.text))
    except pd.errors.EmptyDataError:
        logger.warning(
            "XKDR returned an empty CSV: "
            "station=%s pollutant=%s",
            station_id,
            pollutant,
        )
        return []
    except Exception:
        logger.exception(
            "Could not parse XKDR CSV: "
            "station=%s pollutant=%s",
            station_id,
            pollutant,
        )
        raise

    required_columns = {"period_start", "mean"}

    if not required_columns.issubset(df.columns):
        logger.error(
            "Unexpected XKDR CSV format. "
            "Expected columns=%s received columns=%s",
            required_columns,
            list(df.columns),
        )
        raise ValueError(
            "Unexpected XKDR response format."
        )

    df["period_start"] = pd.to_datetime(
        df["period_start"],
        errors="coerce",
    )

    df["mean"] = pd.to_numeric(
        df["mean"],
        errors="coerce",
    )

    df = df.dropna(
        subset=["period_start", "mean"]
    )

    df = df.sort_values("period_start")

    df = df.drop_duplicates(
        subset=["period_start"],
        keep="last",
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

    logger.info(
        "XKDR history retrieved: "
        "station=%s pollutant=%s observations=%s",
        station_id,
        pollutant,
        len(observations),
    )

    return observations