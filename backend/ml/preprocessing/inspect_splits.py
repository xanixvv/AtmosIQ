import pandas as pd
from pathlib import Path

FILES = [
    Path("datasets/forecasting_splits/pm25_splits.csv"),
    Path("datasets/forecasting_splits/pm10_splits.csv")
]

for file in FILES:
    print("\n" + "=" * 60)
    print(file.name)
    print("=" * 60)

    df = pd.read_csv(file)
    df["period_start"] = pd.to_datetime(df["period_start"])

    print("\nColumns:")
    print(df.columns.tolist())

    print("\nDate ranges by split:")
    for split in ["train", "validation", "test"]:
        subset = df[df["split"] == split]

        print(
            f"{split:12} "
            f"{subset['period_start'].min()} "
            f"to {subset['period_start'].max()} "
            f"| rows: {len(subset):,}"
        )

    print("\nRows by station:")
    print(
        df.groupby(["station_id", "split"])
        .size()
        .unstack(fill_value=0)
    )