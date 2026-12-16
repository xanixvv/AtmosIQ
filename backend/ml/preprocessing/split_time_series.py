
import pandas as pd
from pathlib import Path

# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

INPUT_DIR = Path("datasets/forecasting_features")

OUTPUT_DIR = Path("datasets/forecasting_splits")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

POLLUTANT_FILES = {
    "PM2.5": "pm25_features.csv",
    "PM10": "pm10_features.csv"
}

MAX_HORIZON_HOURS = 48


# --------------------------------------------------
# SPLIT FUNCTION
# --------------------------------------------------

def split_station(group):

    group = group.sort_values("period_start").copy()

    timestamps = pd.DatetimeIndex(
        group["period_start"].drop_duplicates().sort_values()
    )

    if len(timestamps) < 100:
        group["split"] = "insufficient_data"
        return group

    # Chronological boundaries based on unique timestamps.
    train_boundary = timestamps[
        int(len(timestamps) * 0.70)
    ]

    validation_boundary = timestamps[
        int(len(timestamps) * 0.85)
    ]

    # Purge 48 hours before each boundary.
    train_end = (
        train_boundary -
        pd.Timedelta(hours=MAX_HORIZON_HOURS)
    )

    validation_end = (
        validation_boundary -
        pd.Timedelta(hours=MAX_HORIZON_HOURS)
    )

    test_end = (
        timestamps[-1] -
        pd.Timedelta(hours=MAX_HORIZON_HOURS)
    )

    group["split"] = "excluded"

    # Training period
    group.loc[
        group["period_start"] < train_end,
        "split"
    ] = "train"

    # Validation period
    group.loc[
        (group["period_start"] >= train_boundary) &
        (group["period_start"] < validation_end),
        "split"
    ] = "validation"

    # Testing period
    group.loc[
        (group["period_start"] >= validation_boundary) &
        (group["period_start"] <= test_end),
        "split"
    ] = "test"

    return group


# --------------------------------------------------
# PROCESS EACH POLLUTANT
# --------------------------------------------------

for pollutant, filename in POLLUTANT_FILES.items():

    print(f"\nProcessing {pollutant}...")

    data = pd.read_csv(INPUT_DIR / filename)

    data["period_start"] = pd.to_datetime(
        data["period_start"]
    )

    # The initial forecasting experiment predicts
    # the pollution concentration 48 hours ahead.
    # Rows without an actual 48-hour target cannot
    # be used for supervised training or evaluation.

    data = data.dropna(
        subset=["target_48h"]
    ).copy()

    # Split each monitoring station independently.
    data = (
        data.groupby(
            "station_id",
            group_keys=False
        )
        .apply(split_station, include_groups=True)
        .reset_index(drop=True)
    )

    # Remove rows excluded by the chronological
    # boundaries and the 48-hour purge windows.
    data = data[
        data["split"].isin(
            ["train", "validation", "test"]
        )
    ].copy()

    output_file = (
        OUTPUT_DIR /
        f"{'pm25' if pollutant == 'PM2.5' else 'pm10'}_splits.csv"
    )

    data.to_csv(output_file, index=False)

    print("\nSplit counts:")
    print(data["split"].value_counts().to_string())

    print("\nRows by city and split:")
    print(
        data.groupby(["city", "split"])
        .size()
        .unstack(fill_value=0)
        .to_string()
    )

    print("\nTotal usable rows:", len(data))
    print("Saved:", output_file)


print("\n--- CHRONOLOGICAL SPLITTING COMPLETE ---")

