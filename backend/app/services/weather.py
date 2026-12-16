from datetime import datetime
from zoneinfo import ZoneInfo

import requests

IST = ZoneInfo("Asia/Kolkata")
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

HOURLY_FIELDS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
    "pressure_msl",
]


def fetch_weather_for_timestamp(station, target_timestamp):
    """Fetch hourly weather and return only an exact timestamp match."""

    if target_timestamp.tzinfo is None:
        target_timestamp = target_timestamp.replace(tzinfo=IST)
    else:
        target_timestamp = target_timestamp.astimezone(IST)

    params = {
        "latitude": station["latitude"],
        "longitude": station["longitude"],
        "hourly": ",".join(HOURLY_FIELDS),
        "past_days": 3,
        "forecast_days": 1,
        "timezone": "Asia/Kolkata",
    }

    response = requests.get(
        OPEN_METEO_URL,
        params=params,
        timeout=20,
    )
    response.raise_for_status()

    payload = response.json()
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])

    for index, time_value in enumerate(times):
        timestamp = datetime.fromisoformat(
            time_value
        ).replace(tzinfo=IST)

        if timestamp != target_timestamp:
            continue

        result = {"period_start": timestamp.isoformat()}

        for field in HOURLY_FIELDS:
            values = hourly.get(field, [])

            if index >= len(values) or values[index] is None:
                return None

            result[field] = float(values[index])

        return result

    return None
