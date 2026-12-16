
import pandas as pd
from pathlib import Path

# Original downloads
INPUT_DIR = Path("datasets/forecasting")

# Cleaned files will be saved separately
OUTPUT_DIR = Path("datasets/forecasting_cleaned")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

reports = []

for file in INPUT_DIR.glob("*.csv"):
    df = pd.read_csv(file)

    original_rows = len(df)

    # Convert timestamps into actual datetime values
    df["period_start"] = pd.to_datetime(df["period_start"])

    # Identify the actual month and year of every measurement
    df["actual_year"] = df["period_start"].dt.year
    df["actual_month"] = df["period_start"].dt.month

    # Keep only measurements belonging to the month
    # that originally requested them
    correct_month = (
        (df["actual_year"] == df["year_requested"])
        & (df["actual_month"] == df["month_requested"])
    )

    df = df[correct_month].copy()
    removed_boundary_rows = original_rows - len(df)

    # Remove repeated copies of the same measurement.
    # If measurements differ, they remain for investigation.
    measurement_columns = [
        "station_id",
        "parameter_name",
        "period_start",
        "unit",
        "mean",
        "min",
        "max",
        "n",
    ]

    before_deduplication = len(df)
    df = df.drop_duplicates(subset=measurement_columns)
    removed_exact_duplicates = before_deduplication - len(df)

    # Count timestamps that still have conflicting measurements
    duplicate_keys = df.duplicated(
        subset=["station_id", "parameter_name", "period_start"],
        keep=False
    )

    conflicting_rows = int(duplicate_keys.sum())

    # Remove helper columns before saving
    df = df.drop(columns=["actual_year", "actual_month"])

    # Save cleaned copy
    output_file = OUTPUT_DIR / file.name
    df.to_csv(output_file, index=False)

    reports.append({
        "file": file.name,
        "original_rows": original_rows,
        "removed_boundary_rows": removed_boundary_rows,
        "removed_exact_duplicates": removed_exact_duplicates,
        "remaining_conflicting_rows": conflicting_rows,
        "cleaned_rows": len(df),
    })

    print(f"Processed: {file.name}")
    print(f"  Original rows: {original_rows}")
    print(f"  Removed boundary rows: {removed_boundary_rows}")
    print(f"  Removed exact duplicates: {removed_exact_duplicates}")
    print(f"  Remaining conflicting rows: {conflicting_rows}")
    print(f"  Cleaned rows: {len(df)}")

# Save an overall cleaning report
report_df = pd.DataFrame(reports)

report_dir = Path("datasets/reports")
report_dir.mkdir(parents=True, exist_ok=True)

report_df.to_csv(
    report_dir / "forecasting_cleaning_report.csv",
    index=False
)

print("\nCLEANING COMPLETE")
print("Cleaned files:", len(reports))
print("Output folder:", OUTPUT_DIR)
print("Report: datasets/reports/forecasting_cleaning_report.csv")
