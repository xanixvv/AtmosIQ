from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

IST = ZoneInfo("Asia/Kolkata")

FEATURE_COLUMNS = [
    "value", "hour", "day_of_week", "day_of_month", "month",
    "is_weekend", "hour_sin", "hour_cos", "month_sin",
    "month_cos", "lag_1h", "lag_3h", "lag_6h",
    "lag_12h", "lag_24h", "rolling_mean_6h",
    "rolling_mean_12h", "rolling_mean_24h",
    "temperature_2m", "relative_humidity_2m",
    "precipitation", "wind_speed_10m",
    "wind_direction_sin", "wind_direction_cos",
    "pressure_msl", "station_id"
]


def _validated_history(observations):
    if len(observations) < 25:
        raise ValueError("At least 25 hourly observations are required.")

    ordered = sorted(
        observations,
        key=lambda item: item["observed_at"]
    )[-25:]

    timestamps = []

    for item in ordered:
        timestamp = datetime.fromisoformat(item["observed_at"])

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=IST)
        else:
            timestamp = timestamp.astimezone(IST)

        timestamps.append(timestamp)

    for previous, current in zip(timestamps, timestamps[1:]):
        if current - previous != timedelta(hours=1):
            raise ValueError("History contains missing or irregular hours.")

    values = np.array(
        [float(item["value"]) for item in ordered],
        dtype=float
    )

    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("History contains invalid pollutant values.")

    return ordered, timestamps, values


def build_pm10_features(station_id, observations, weather):
    """Reproduce the 26 training features for PM10."""

    ordered, timestamps, values = _validated_history(observations)
    timestamp = timestamps[-1]

    weather_timestamp = datetime.fromisoformat(weather["period_start"])

    if weather_timestamp.tzinfo is None:
        weather_timestamp = weather_timestamp.replace(tzinfo=IST)
    else:
        weather_timestamp = weather_timestamp.astimezone(IST)

    if weather_timestamp != timestamp:
        raise ValueError("Weather timestamp must match latest PM10 observation.")

    required_weather = [
        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "wind_speed_10m",
        "wind_direction_10m",
        "pressure_msl"
    ]

    weather_values = {}

    for key in required_weather:
        value = float(weather[key])

        if not np.isfinite(value):
            raise ValueError(f"Invalid weather feature: {key}")

        weather_values[key] = value

    hour = timestamp.hour
    month = timestamp.month
    wind_radians = np.radians(weather_values["wind_direction_10m"])

    row = {
        "value": values[-1],
        "hour": hour,
        "day_of_week": timestamp.weekday(),
        "day_of_month": timestamp.day,
        "month": month,
        "is_weekend": int(timestamp.weekday() >= 5),
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "month_sin": np.sin(2 * np.pi * month / 12),
        "month_cos": np.cos(2 * np.pi * month / 12),
        "lag_1h": values[-2],
        "lag_3h": values[-4],
        "lag_6h": values[-7],
        "lag_12h": values[-13],
        "lag_24h": values[-25],
        "rolling_mean_6h": values[-7:-1].mean(),
        "rolling_mean_12h": values[-13:-1].mean(),
        "rolling_mean_24h": values[:-1].mean(),
        "temperature_2m": weather_values["temperature_2m"],
        "relative_humidity_2m": weather_values["relative_humidity_2m"],
        "precipitation": weather_values["precipitation"],
        "wind_speed_10m": weather_values["wind_speed_10m"],
        "wind_direction_sin": np.sin(wind_radians),
        "wind_direction_cos": np.cos(wind_radians),
        "pressure_msl": weather_values["pressure_msl"],
        "station_id": station_id
    }

    return pd.DataFrame([row], columns=FEATURE_COLUMNS)


def predict_pm10_48h(model, station_id, observations, weather):
    """Predict one PM10 concentration 48 hours ahead."""

    ordered, timestamps, _ = _validated_history(observations)

    features = build_pm10_features(station_id, ordered, weather)
    prediction = float(model.predict(features)[0])

    if not np.isfinite(prediction) or prediction < 0:
        raise ValueError("Model returned an invalid PM10 prediction.")

    latest_timestamp = timestamps[-1]

    return {
        "pollutant": "PM10",
        "predicted_value": prediction,
        "unit": "µg/m³",
        "horizon_hours": 48,
        "prediction_for": (
            latest_timestamp + timedelta(hours=48)
        ).isoformat(),
        "input_timestamp": latest_timestamp.isoformat(),
        "model": "weather_xgboost_pm10"
    }


def predict_pm25_48h(observations):
    """PM2.5 persistence baseline using the latest valid observation."""

    if not observations:
        raise ValueError("At least one PM2.5 observation is required.")

    valid_observations = []

    for item in observations:
        try:
            timestamp = datetime.fromisoformat(item["observed_at"])

            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=IST)
            else:
                timestamp = timestamp.astimezone(IST)

            value = float(item["value"])

            if not np.isfinite(value) or value < 0:
                continue

            valid_observations.append((timestamp, value))

        except (KeyError, TypeError, ValueError):
            continue

    if not valid_observations:
        raise ValueError("No valid PM2.5 observations are available.")

    timestamp, prediction = max(
        valid_observations,
        key=lambda observation: observation[0]
    )

    return {
        "pollutant": "PM2.5",
        "predicted_value": prediction,
        "unit": "µg/m³",
        "horizon_hours": 48,
        "prediction_for": (
            timestamp + timedelta(hours=48)
        ).isoformat(),
        "input_timestamp": timestamp.isoformat(),
        "model": "persistence_baseline",
        "model_type": "baseline",
    }
