
# CPCB India AQI sub-index calculation
# Concentrations are in µg/m³.

BREAKPOINTS = {
    "PM2.5": [
        (0, 30, 0, 50),
        (30, 60, 50, 100),
        (60, 90, 100, 200),
        (90, 120, 200, 300),
        (120, 250, 300, 400),
    ],
    "PM10": [
        (0, 50, 0, 50),
        (50, 100, 50, 100),
        (100, 250, 100, 200),
        (250, 350, 200, 300),
        (350, 430, 300, 400),
    ],
}

def calculate_sub_index(pollutant, concentration):
    """Calculate CPCB pollutant-specific sub-index."""

    if pollutant not in BREAKPOINTS:
        raise ValueError("Unsupported pollutant.")

    if concentration is None or concentration < 0:
        return None

    ranges = BREAKPOINTS[pollutant]

    for low_c, high_c, low_i, high_i in ranges:
        if low_c <= concentration <= high_c:
            index = (
                (high_i - low_i)
                / (high_c - low_c)
            ) * (concentration - low_c) + low_i

            return round(index)

    # Concentrations beyond the highest breakpoint
    return 500

def get_aqi_category(aqi):
    if aqi is None:
        return "Insufficient data"
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Satisfactory"
    if aqi <= 200:
        return "Moderate"
    if aqi <= 300:
        return "Poor"
    if aqi <= 400:
        return "Very Poor"
    return "Severe"


def calculate_overall_aqi(pollutant_indices):
    """
    Calculate overall CPCB AQI from valid pollutant sub-indices.

    Requires at least three valid pollutants, including
    PM2.5 or PM10. The highest sub-index determines AQI.
    """

    import math

    valid_indices = {}

    for pollutant, value in pollutant_indices.items():
        if (
            value is None
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            continue

        valid_indices[pollutant] = min(
            500, round(value)
        )

    particulate_available = any(
        pollutant in valid_indices
        for pollutant in ("PM2.5", "PM10")
    )

    if len(valid_indices) < 3 or not particulate_available:
        return {
            "overall_aqi": None,
            "status": "insufficient_pollutant_coverage",
            "pollutants_used": list(valid_indices.keys()),
        }

    overall_aqi = max(valid_indices.values())

    return {
        "overall_aqi": overall_aqi,
        "status": "calculated",
        "pollutants_used": list(valid_indices.keys()),
    }
