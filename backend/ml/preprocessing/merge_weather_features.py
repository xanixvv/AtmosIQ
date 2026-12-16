
import numpy as np
import pandas as pd
from pathlib import Path


# --------------------------------------------------
# PATHS
# --------------------------------------------------

WEATHER_FILE = Path(
    "datasets/weather/india_historical_weather_2022_2025.csv"
)

SPLIT_DIR = Path("datasets/forecasting_splits")

OUTPUT_DIR = Path("datasets/forecasting_weather_splits")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# LOAD WEATHER DATA
# --------------------------------------------------

print("\nLOADING WEATHER DATA")
print("--------------------")

weather = pd.read_csv(WEATHER_FILE)

weather["period_start"] = pd.to_datetime(
    weather["period_start"]
)

# Convert wind direction from degrees to radians.
wind_radians = np.deg2rad(weather["wind_direction_10m"])

# Cyclical encoding: handles the 0/360-degree boundary.
weather["wind_direction_sin"] = np.sin(wind_radians)
weather["wind_direction_cos"] = np.cos(wind_radians)

weather_features = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_sin",
    "wind_direction_cos",
    "pressure_msl",
]

weather = weather[
    ["station_id", "period_start"] + weather_features
]

# Make sure weather data has unique station-hour keys.
if weather.duplicated(
    ["station_id", "period_start"]
).any():
    raise ValueError("Duplicate weather station-hour records found.")

print("Weather rows:", len(weather))
print("Weather features:", weather_features)


# --------------------------------------------------
# MERGE WITH EXISTING CHRONOLOGICAL SPLITS
# --------------------------------------------------

for pollutant in ["pm25", "pm10"]:

    print("\n" + "=" * 60)
    print(f"MERGING WEATHER: {pollutant.upper()}")
    print("=" * 60)

    input_file = SPLIT_DIR / f"{pollutant}_splits.csv"

    pollution = pd.read_csv(input_file)

    pollution["period_start"] = pd.to_datetime(
        pollution["period_start"]
    )

    original_rows = len(pollution)

    enhanced = pollution.merge(
        weather,
        on=["station_id", "period_start"],
        how="left",
        validate="many_to_one",
        indicator=True
    )

    matched = (enhanced["_merge"] == "both").sum()
    unmatched = (enhanced["_merge"] == "left_only").sum()

    enhanced = enhanced.drop(columns=["_merge"])

    # Never silently continue with missing weather.
    if unmatched > 0:
        raise ValueError(
            f"{pollutant}: {unmatched} rows have no weather match."
        )

    if len(enhanced) != original_rows:
        raise ValueError(
            f"{pollutant}: row count changed after merging."
        )

    if enhanced[weather_features].isna().any().any():
        raise ValueError(
            f"{pollutant}: missing weather feature values found."
        )

    output_file = (
        OUTPUT_DIR / f"{pollutant}_weather_splits.csv"
    )

    enhanced.to_csv(output_file, index=False)

    print("Original rows:", original_rows)
    print("Matched rows:", matched)
    print("Unmatched rows:", unmatched)
    print("Final rows:", len(enhanced))

    print("\nRows by split:")
    print(enhanced["split"].value_counts())

    print("\nSaved:", output_file)


print("\n" + "=" * 60)
print("WEATHER FEATURE MERGING COMPLETED")
print("=" * 60)
