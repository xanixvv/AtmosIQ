
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.services.analytics import build_daily_summaries

IST = ZoneInfo("Asia/Kolkata")


def make_observation(hour, value, minute=0):
    timestamp = datetime(
        2026, 11, 1, hour, minute, tzinfo=IST
    )

    return {
        "observed_at": timestamp.isoformat(),
        "value": value,
        "freshness": "stale",
    }


def test_24_unique_hours_counted():
    observations = [
        make_observation(hour, 20)
        for hour in range(24)
    ]

    result = build_daily_summaries(
        observations,
        observations,
        date(2026, 11, 1),
        date(2026, 11, 1),
    )

    assert result[0]["PM2.5"]["valid_hours"] == 24
    assert result[0]["PM10"]["valid_hours"] == 24
    assert result[0]["PM2.5"]["completeness_percent"] == 100


def test_duplicate_hour_counted_once():
    observations = [
        make_observation(10, 20, 0),
        make_observation(10, 30, 30),
    ]

    result = build_daily_summaries(
        observations,
        [],
        date(2026, 11, 1),
        date(2026, 11, 1),
    )

    assert result[0]["PM2.5"]["valid_hours"] == 1
    assert result[0]["PM2.5"]["average"] == 30


def test_negative_values_ignored():
    observations = [
        make_observation(10, -5),
        make_observation(11, 20),
    ]

    result = build_daily_summaries(
        observations,
        [],
        date(2026, 11, 1),
        date(2026, 11, 1),
    )

    assert result[0]["PM2.5"]["valid_hours"] == 1
    assert result[0]["PM2.5"]["average"] == 20


def test_missing_values_ignored():
    observations = [
        make_observation(10, None),
        make_observation(11, 25),
    ]

    result = build_daily_summaries(
        observations,
        [],
        date(2026, 11, 1),
        date(2026, 11, 1),
    )

    assert result[0]["PM2.5"]["valid_hours"] == 1
    assert result[0]["PM2.5"]["average"] == 25


def test_empty_day_returns_no_data():
    result = build_daily_summaries(
        [],
        [],
        date(2026, 11, 1),
        date(2026, 11, 1),
    )

    assert result[0]["PM2.5"]["average"] is None
    assert result[0]["PM2.5"]["valid_hours"] == 0
    assert result[0]["PM2.5"]["freshness"] == "no_data"

