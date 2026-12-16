
import pandas as pd
import pytest

from app.services import firewatch


def test_distance_calculation():
    distance = firewatch._distance_km(
        12.9135, 77.5951,
        12.8308, 77.5683,
    )

    assert 8 <= distance <= 10


def test_parse_detection():
    row = pd.Series({
        "latitude": 12.97,
        "longitude": 77.59,
        "acq_date": "2026-12-16",
        "acq_time": 1354,
        "satellite": "N20",
        "instrument": "VIIRS",
        "confidence": "h",
        "frp": 22.57,
        "bright_ti4": 367.0,
        "daynight": "D",
    })

    result = firewatch._parse_detection(
        row, "VIIRS_NOAA20_NRT"
    )

    assert result is not None
    assert result["latitude"] == 12.97
    assert result["satellite"] == "N20"
    assert result["confidence"] == "h"
    assert result["frp_mw"] == 22.57
    assert result["detection_type"] == "satellite_thermal_anomaly"


def test_invalid_coordinates_are_rejected():
    row = pd.Series({
        "latitude": 120,
        "longitude": 77.59,
        "acq_date": "2026-12-16",
        "acq_time": 1354,
        "satellite": "N20",
        "instrument": "VIIRS",
        "confidence": "h",
        "frp": 2.0,
        "bright_ti4": 330.0,
        "daynight": "D",
    })

    assert firewatch._parse_detection(
        row, "VIIRS_NOAA20_NRT"
    ) is None


def test_fetch_requires_api_key(monkeypatch):
    monkeypatch.setattr(
        firewatch, "FIRMS_MAP_KEY", None
    )

    with pytest.raises(RuntimeError):
        firewatch.fetch_fire_detections()


def test_invalid_days_are_rejected(monkeypatch):
    monkeypatch.setattr(
        firewatch, "FIRMS_MAP_KEY", "test-key"
    )

    with pytest.raises(ValueError):
        firewatch.fetch_fire_detections(days=10)


def test_station_proximity_and_deduplication(monkeypatch):
    monkeypatch.setattr(
        firewatch, "FIRMS_MAP_KEY", "test-key"
    )

    stations = [
        {
            "station_id": "site_162",
            "station_name": "BTM Layout",
            "city": "Bengaluru",
            "latitude": 12.9135218,
            "longitude": 77.5950804,
        }
    ]

    detection = {
        "latitude": 12.8308,
        "longitude": 77.56827,
        "acquired_at": "2026-12-16T13:54:00+05:30",
        "satellite": "N20",
        "instrument": "VIIRS",
        "confidence": "n",
        "frp_mw": 2.0,
        "brightness": 331.5,
        "daynight": "D",
        "source": "VIIRS_NOAA20_NRT",
        "detection_type": "satellite_thermal_anomaly",
    }

    monkeypatch.setattr(
        firewatch, "get_stations",
        lambda: stations,
    )

    monkeypatch.setattr(
        firewatch, "_fetch_source",
        lambda source, days: [detection],
    )

    result = firewatch.fetch_fire_detections(
        days=1, radius_km=100
    )

    # The same detection returned by three satellite feeds
    # should be deduplicated.
    assert result["detection_count"] == 1

    assert result["stations"][0]["station_id"] == "site_162"
    assert result["stations"][0]["detection_count"] == 1

    assert (
        result["detections"][0]["nearest_station"]["city"]
        == "Bengaluru"
    )

    assert (
        result["detections"][0]["distance_to_station_km"]
        < 10
    )

from app.services import firewatch


def test_cluster_hotspots_groups_nearby_detections():
    detections = [
        {
            "latitude": 12.9716,
            "longitude": 77.5946,
            "acquired_at": "2026-12-16T10:00:00+05:30",
            "frp": 12.5,
            "satellite": "VIIRS_NOAA20",
            "confidence": "h",
        },
        {
            "latitude": 12.9750,
            "longitude": 77.5960,
            "acquired_at": "2026-12-16T10:10:00+05:30",
            "frp": 18.0,
            "satellite": "VIIRS_NOAA21",
            "confidence": "n",
        },
    ]

    clusters = firewatch.cluster_hotspots(
        detections,
        cluster_radius_km=5,
    )

    assert len(clusters) == 1
    assert clusters[0]["detection_count"] == 2
    assert clusters[0]["max_frp_mw"] == 18.0
    assert len(clusters[0]["satellites"]) == 2


def test_cluster_hotspots_separates_distant_detections():
    detections = [
        {
            "latitude": 12.9716,
            "longitude": 77.5946,
            "acquired_at": "2026-12-16T10:00:00+05:30",
            "frp": 10,
        },
        {
            "latitude": 13.10,
            "longitude": 77.80,
            "acquired_at": "2026-12-16T10:00:00+05:30",
            "frp": 20,
        },
    ]

    clusters = firewatch.cluster_hotspots(
        detections,
        cluster_radius_km=5,
    )

    assert len(clusters) == 2


def test_cluster_hotspots_separates_detections_over_24_hours():
    detections = [
        {
            "latitude": 12.9716,
            "longitude": 77.5946,
            "acquired_at": "2026-12-14T10:00:00+05:30",
        },
        {
            "latitude": 12.9717,
            "longitude": 77.5947,
            "acquired_at": "2026-12-16T10:00:00+05:30",
        },
    ]

    clusters = firewatch.cluster_hotspots(
        detections,
        cluster_radius_km=5,
    )

    assert len(clusters) == 2


def test_firewatch_cache_reuses_result(monkeypatch):
    firewatch._FIREWATCH_CACHE.clear()

    calls = []

    def fake_fetch(days=1, radius_km=100):
        calls.append(1)
        return {
            "status": "success",
            "source": "NASA FIRMS",
            "retrieved_at": "2026-12-16T10:00:00+05:30",
            "detections": [
                {
                    "latitude": 12.9716,
                    "longitude": 77.5946,
                    "acquired_at": "2026-12-16T10:00:00+05:30",
                    "frp": 10,
                }
            ],
        }

    monkeypatch.setattr(
        firewatch,
        "_fetch_fire_detections_uncached",
        fake_fetch,
    )

    first = firewatch.fetch_fire_detections(days=1, radius_km=100)
    second = firewatch.fetch_fire_detections(days=1, radius_km=100)

    assert len(calls) == 1
    assert first["cluster_count"] == 1
    assert second["cluster_count"] == 1

    # Returned objects should not share mutable state.
    first["detections"].clear()
    assert len(second["detections"]) == 1

    firewatch._FIREWATCH_CACHE.clear()


def test_station_activity_summary(monkeypatch):
    monkeypatch.setattr(
        firewatch,
        "get_stations",
        lambda: [
            {
                "station_id": "site_162",
                "station_name": "BTM Layout",
                "city": "Bengaluru",
                "latitude": 12.9135,
                "longitude": 77.5951,
            }
        ],
    )

    detections = [
        {
            "nearest_station_id": "site_162",
            "frp": 12.0,
        },
        {
            "nearest_station_id": "site_162",
            "frp": 18.0,
        },
    ]

    clusters = [
        {
            "nearest_station_ids": ["site_162"],
            "centroid": {
                "latitude": 12.9140,
                "longitude": 77.5955,
            },
        }
    ]

    result = firewatch.build_station_activity(detections, clusters)

    assert len(result) == 1
    assert result[0]["detection_count"] == 2
    assert result[0]["cluster_count"] == 1
    assert result[0]["max_frp_mw"] == 18.0
    assert result[0]["mean_frp_mw"] == 15.0
    assert result[0]["nearest_cluster_distance_km"] is not None
