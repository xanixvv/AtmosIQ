
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.services.forecasting import (
    predict_pm25_48h,
    _validated_history,
)

IST = ZoneInfo("Asia/Kolkata")


def test_pm25_forecast_accepts_one_observation():
    timestamp = datetime(2026, 12, 17, 10, 0, tzinfo=IST)

    result = predict_pm25_48h([
        {
            "observed_at": timestamp.isoformat(),
            "value": 45.5,
        }
    ])

    assert result["pollutant"] == "PM2.5"
    assert result["predicted_value"] == 45.5
    assert result["model"] == "persistence_baseline"
    assert result["horizon_hours"] == 48
    assert result["input_timestamp"] == timestamp.isoformat()


def test_pm25_uses_latest_valid_observation():
    now = datetime(2026, 12, 17, 10, 0, tzinfo=IST)

    result = predict_pm25_48h([
        {
            "observed_at": now.isoformat(),
            "value": 30,
        },
        {
            "observed_at": (now + timedelta(hours=1)).isoformat(),
            "value": None,
        },
        {
            "observed_at": (now + timedelta(hours=2)).isoformat(),
            "value": 55,
        },
    ])

    assert result["predicted_value"] == 55


def test_pm25_rejects_empty_history():
    with pytest.raises(ValueError):
        predict_pm25_48h([])


def test_pm25_rejects_all_invalid_observations():
    with pytest.raises(ValueError):
        predict_pm25_48h([
            {
                "observed_at": "2026-12-17T10:00:00+05:30",
                "value": -10,
            }
        ])


def test_pm10_still_requires_25_observations():
    with pytest.raises(ValueError):
        _validated_history([
            {
                "observed_at": "2026-12-17T10:00:00+05:30",
                "value": 50,
            }
        ])
