
from datetime import date

from app import main


def test_aqi_does_not_report_overall_with_only_two_pollutants(monkeypatch):
    monkeypatch.setattr(
        main,
        "get_station_or_404",
        lambda station_id: {"station_id": station_id},
    )

    monkeypatch.setattr(
        main,
        "fetch_station_history",
        lambda station_id, pollutant, start, end: [],
    )

    monkeypatch.setattr(
        main,
        "build_daily_summaries",
        lambda pm25, pm10, start, end: [
            {
                "date": "2026-12-16",
                "PM2.5": {
                    "average": 45.0,
                    "valid_hours": 24,
                    "freshness": "fresh",
                },
                "PM10": {
                    "average": 80.0,
                    "valid_hours": 24,
                    "freshness": "fresh",
                },
            }
        ],
    )

    result = main.air_quality_aqi(
        station_id="site_118",
        start=date(2026, 12, 16),
        end=date(2026, 12, 16),
    )

    day = result["results"][0]

    assert day["pollutant_sub_indices"]["PM2.5"]["sub_index"] is not None
    assert day["pollutant_sub_indices"]["PM10"]["sub_index"] is not None
    assert day["overall_aqi"] is None
    assert day["overall_aqi_status"] == "insufficient_pollutant_coverage"


def test_aqi_rejects_future_date():
    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        main.air_quality_aqi(
            station_id="site_118",
            start=date(2099, 1, 1),
            end=date(2099, 1, 1),
        )

    assert error.value.status_code == 400
