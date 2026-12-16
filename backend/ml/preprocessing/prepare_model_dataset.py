
import pandas as pd
from pathlib import Path

INPUT_DIR = Path("datasets/forecasting_cleaned")
OUTPUT_DIR = Path("datasets/forecasting_model")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

frames = []

for file in INPUT_DIR.glob("*.csv"):
    df = pd.read_csv(file)

    df["period_start"] = pd.to_datetime(df["period_start"])
    df["source_file"] = file.name

    frames.append(df)

data = pd.concat(frames, ignore_index=True)

# Mark suspicious values without destroying the original measurements.
data["is_exact_ceiling"] = data["mean"].isin([999.99, 1000.0])
data["is_above_500"] = data["mean"] > 500

# Version 1: all cleaned observations, with quality flags.
data.to_csv(
    OUTPUT_DIR / "forecasting_all_flagged.csv",
    index=False
)

# Version 2: exclude only exact ceiling-like values.
# Other high readings remain available for the first experiment.
model_data = data[~data["is_exact_ceiling"]].copy()

model_data = model_data.sort_values(
    ["station_id", "parameter_name", "period_start"]
)

model_data.to_csv(
    OUTPUT_DIR / "forecasting_no_exact_ceiling.csv",
    index=False
)

print("\n--- DATASET PREPARATION SUMMARY ---")
print("Total original cleaned rows:", len(data))
print("Exact ceiling rows flagged:", int(data["is_exact_ceiling"].sum()))
print("Other readings above 500:", int(
    (data["is_above_500"] & ~data["is_exact_ceiling"]).sum()
))
print("Rows in experimental model dataset:", len(model_data))
print("Rows excluded:", len(data) - len(model_data))

print("\nFiles saved in:", OUTPUT_DIR)
