
import pytest

from app.services.aqi import calculate_overall_aqi
from app.services.aqi import (
    calculate_sub_index,
    get_aqi_category,
)


def test_pm25_good_range():
    assert calculate_sub_index("PM2.5", 15) == 25


def test_pm10_good_range():
    assert calculate_sub_index("PM10", 25) == 25


def test_pm25_breakpoint():
    assert calculate_sub_index("PM2.5", 30) == 50


def test_pm10_breakpoint():
    assert calculate_sub_index("PM10", 50) == 50


def test_pm25_moderate_range():
    assert calculate_sub_index("PM2.5", 75) == 150


def test_pm10_moderate_range():
    assert calculate_sub_index("PM10", 175) == 150


def test_negative_concentration():
    assert calculate_sub_index("PM2.5", -5) is None


def test_missing_concentration():
    assert calculate_sub_index("PM10", None) is None


def test_unsupported_pollutant():
    with pytest.raises(ValueError):
        calculate_sub_index("NO2", 50)


@pytest.mark.parametrize(
    "value, expected",
    [
        (25, "Good"),
        (75, "Satisfactory"),
        (150, "Moderate"),
        (250, "Poor"),
        (350, "Very Poor"),
        (450, "Severe"),
    ],
)
def test_aqi_categories(value, expected):
    assert get_aqi_category(value) == expected


def test_pm25_above_severe_threshold():
    assert calculate_sub_index("PM2.5", 300) == 500


def test_pm10_above_severe_threshold():
    assert calculate_sub_index("PM10", 500) == 500


def test_pm25_at_severe_threshold():
    assert calculate_sub_index("PM2.5", 250) == 400


def test_pm10_at_severe_threshold():
    assert calculate_sub_index("PM10", 430) == 400


def test_zero_concentration():
    assert calculate_sub_index("PM2.5", 0) == 0


def test_none_category():
    assert get_aqi_category(None) == "Insufficient data"


def test_overall_aqi_with_three_pollutants():
    result = calculate_overall_aqi({
        "PM2.5": 75,
        "PM10": 120,
        "NO2": 60,
    })

    assert result["overall_aqi"] == 120
    assert result["status"] == "calculated"


def test_overall_aqi_requires_three_pollutants():
    result = calculate_overall_aqi({
        "PM2.5": 75,
        "PM10": 120,
    })

    assert result["overall_aqi"] is None
    assert result["status"] == "insufficient_pollutant_coverage"


def test_overall_aqi_requires_particulate_pollutant():
    result = calculate_overall_aqi({
        "NO2": 80,
        "SO2": 60,
        "CO": 90,
    })

    assert result["overall_aqi"] is None


def test_overall_aqi_ignores_missing_pollutants():
    result = calculate_overall_aqi({
        "PM2.5": 75,
        "PM10": None,
        "NO2": 60,
        "SO2": None,
    })

    assert result["overall_aqi"] is None


def test_overall_aqi_is_capped_at_500():
    result = calculate_overall_aqi({
        "PM2.5": 600,
        "PM10": 450,
        "NO2": 300,
    })

    assert result["overall_aqi"] == 500
