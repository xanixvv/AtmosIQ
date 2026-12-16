
import pandas as pd
import numpy as np
from pathlib import Path

# --------------------------------------------------
# 1. SETTINGS
# --------------------------------------------------

INPUT_FILE = Path(
    "datasets/forecasting_model/forecasting_no_exact_ceiling.csv"
)

OUTPUT_DIR = Path("datasets/forecasting_features")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LAG_HOURS = [1, 3, 6, 12, 24]
ROLLING_WINDOWS = [6, 12, 24]
PREDICTION_HORIZONS = [1, 6, 12, 24, 48]

POLLUTANTS = ["PM2.5", "PM10"]


# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

print("Loading dataset...")

data = pd.read_csv(INPUT_FILE)
data["period_start"] = pd.to_datetime(data["period_start"])

print("Rows loaded:", len(data))
print("Pollutants:", data["parameter_name"].unique())


# --------------------------------------------------
# 3. FEATURE ENGINEERING FUNCTION
# --------------------------------------------------

def create_features_for_pollutant(data, pollutant):

    pollutant_data = data[
        data["parameter_name"] == pollutant
    ].copy()

    station_results = []

    for station_id, group in pollutant_data.groupby("station_id"):

        group = group.sort_values("period_start")

        city = group["city"].iloc[0]

        # One measurement per timestamp.
        # If duplicates exist, combine them using their mean.
        series = (
            group.groupby("period_start")["mean"]
            .mean()
            .sort_index()
        )

        # Create a complete hourly timeline.
        # Missing hours become NaN rather than being skipped.
        full_hours = pd.date_range(
            start=series.index.min(),
            end=series.index.max(),
            freq="h"
        )

        series = series.reindex(full_hours)

        df = pd.DataFrame({
            "period_start": full_hours,
            "station_id": station_id,
            "city": city,
            "pollutant": pollutant,
            "value": series.values
        })

        # --------------------------------------------------
        # CALENDAR FEATURES
        # --------------------------------------------------

        timestamp = df["period_start"]

        df["hour"] = timestamp.dt.hour
        df["day_of_week"] = timestamp.dt.dayofweek
        df["day_of_month"] = timestamp.dt.day
        df["month"] = timestamp.dt.month

        df["is_weekend"] = (
            df["day_of_week"] >= 5
        ).astype(int)

        df["hour_sin"] = np.sin(
            2 * np.pi * df["hour"] / 24
        )

        df["hour_cos"] = np.cos(
            2 * np.pi * df["hour"] / 24
        )

        df["month_sin"] = np.sin(
            2 * np.pi * df["month"] / 12
        )

        df["month_cos"] = np.cos(
            2 * np.pi * df["month"] / 12
        )

        # --------------------------------------------------
        # LAG FEATURES
        # --------------------------------------------------

        for lag in LAG_HOURS:

            df[f"lag_{lag}h"] = (
                df["value"].shift(lag)
            )

        # --------------------------------------------------
        # ROLLING FEATURES
        # --------------------------------------------------

        previous_values = df["value"].shift(1)

        for window in ROLLING_WINDOWS:

            df[f"rolling_mean_{window}h"] = (
                previous_values
                .rolling(
                    window=window,
                    min_periods=window
                )
                .mean()
            )

        # --------------------------------------------------
        # FUTURE PREDICTION TARGETS
        # --------------------------------------------------

        for horizon in PREDICTION_HORIZONS:

            df[f"target_{horizon}h"] = (
                df["value"].shift(-horizon)
            )

        station_results.append(df)

    return pd.concat(
        station_results,
        ignore_index=True
    )


# --------------------------------------------------
# 4. PROCESS EACH POLLUTANT INDEPENDENTLY
# --------------------------------------------------

for pollutant in POLLUTANTS:

    print(f"\nProcessing {pollutant}...")

    features = create_features_for_pollutant(
        data,
        pollutant
    )

    feature_columns = [
        f"lag_{lag}h"
        for lag in LAG_HOURS
    ]

    feature_columns += [
        f"rolling_mean_{window}h"
        for window in ROLLING_WINDOWS
    ]

    # Remove rows without sufficient historical input.
    # Missing future targets are deliberately retained.
    features = features.dropna(
        subset=feature_columns
    ).copy()

    features = features.sort_values(
        ["station_id", "period_start"]
    ).reset_index(drop=True)

    filename = (
        "pm25_features.csv"
        if pollutant == "PM2.5"
        else "pm10_features.csv"
    )

    output_file = OUTPUT_DIR / filename

    features.to_csv(output_file, index=False)

    print("Rows:", len(features))
    print("Stations:", features["station_id"].nunique())
    print("Cities:")
    print(features["city"].value_counts().to_string())

    target_columns = [
        f"target_{h}h"
        for h in PREDICTION_HORIZONS
    ]

    print("\nMissing future targets:")
    print(
        features[target_columns]
        .isna()
        .sum()
        .to_string()
    )

    print("Saved:", output_file)


print("\n--- FEATURE ENGINEERING FINISHED ---")
