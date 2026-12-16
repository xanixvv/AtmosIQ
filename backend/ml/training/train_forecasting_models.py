
import pandas as pd
import numpy as np
import joblib

from pathlib import Path
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


# --------------------------------------------------
# 1. FOLDERS AND CONFIGURATION
# --------------------------------------------------

INPUT_DIR = Path("datasets/forecasting_splits")
MODEL_DIR = Path("datasets/forecasting_model/trained_models")
REPORT_DIR = Path("datasets/reports")

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

POLLUTANT_FILES = {
    "PM2.5": "pm25_splits.csv",
    "PM10": "pm10_splits.csv"
}

# Features available when making a forecast.
NUMERIC_FEATURES = [
    "value",
    "hour",
    "day_of_week",
    "day_of_month",
    "month",
    "is_weekend",
    "hour_sin",
    "hour_cos",
    "month_sin",
    "month_cos",
    "lag_1h",
    "lag_3h",
    "lag_6h",
    "lag_12h",
    "lag_24h",
    "rolling_mean_6h",
    "rolling_mean_12h",
    "rolling_mean_24h"
]

CATEGORICAL_FEATURES = ["station_id"]

TARGET = "target_48h"


# --------------------------------------------------
# 2. METRIC CALCULATION
# --------------------------------------------------

def calculate_metrics(actual, predicted):

    mae = mean_absolute_error(actual, predicted)

    rmse = np.sqrt(
        mean_squared_error(actual, predicted)
    )

    return mae, rmse


# --------------------------------------------------
# 3. TRAIN AND EVALUATE EACH POLLUTANT
# --------------------------------------------------

all_metrics = []

for pollutant, filename in POLLUTANT_FILES.items():

    print("\n" + "=" * 65)
    print(f"TRAINING MODEL FOR {pollutant}")
    print("=" * 65)

    file_path = INPUT_DIR / filename

    data = pd.read_csv(file_path)

    data["period_start"] = pd.to_datetime(
        data["period_start"]
    )

    # Keep rows with valid targets and features.
    data = data.dropna(
        subset=[TARGET] + NUMERIC_FEATURES + CATEGORICAL_FEATURES
    ).copy()

    # --------------------------------------------------
    # 4. VERIFY CHRONOLOGICAL ORDER PER STATION
    # --------------------------------------------------

    print("\nChecking chronological splits...")

    for station_id, group in data.groupby("station_id"):

        train_dates = group.loc[
            group["split"] == "train", "period_start"
        ]

        val_dates = group.loc[
            group["split"] == "validation", "period_start"
        ]

        test_dates = group.loc[
            group["split"] == "test", "period_start"
        ]

        assert train_dates.max() < val_dates.min(), (
            f"Training/validation overlap: {station_id}"
        )

        assert val_dates.max() < test_dates.min(), (
            f"Validation/test overlap: {station_id}"
        )

    print("All six stations passed chronological checks.")

    # --------------------------------------------------
    # 5. CREATE TRAINING AND VALIDATION SETS
    # --------------------------------------------------

    train = data[data["split"] == "train"].copy()

    validation = data[
        data["split"] == "validation"
    ].copy()

    X_train = train[
        NUMERIC_FEATURES + CATEGORICAL_FEATURES
    ]

    y_train = train[TARGET]

    X_validation = validation[
        NUMERIC_FEATURES + CATEGORICAL_FEATURES
    ]

    y_validation = validation[TARGET]

    print("\nTraining rows:", len(train))
    print("Validation rows:", len(validation))

    # --------------------------------------------------
    # 6. BUILD RANDOM FOREST PIPELINE
    # --------------------------------------------------

    preprocessing = ColumnTransformer(
        transformers=[
            (
                "station",
                OneHotEncoder(handle_unknown="ignore"),
                CATEGORICAL_FEATURES
            ),
            (
                "numeric",
                "passthrough",
                NUMERIC_FEATURES
            )
        ]
    )

    model = Pipeline(
        steps=[
            ("preprocessing", preprocessing),
            (
                "random_forest",
                RandomForestRegressor(
                    n_estimators=200,
                    min_samples_leaf=3,
                    max_features=0.8,
                    random_state=42,
                    n_jobs=-1
                )
            )
        ]
    )

    # --------------------------------------------------
    # 7. TRAIN RANDOM FOREST
    # --------------------------------------------------

    print("\nTraining Random Forest...")

    model.fit(X_train, y_train)

    print("Training complete.")

    # --------------------------------------------------
    # 8. PREDICT ON VALIDATION DATA
    # --------------------------------------------------

    rf_predictions = model.predict(X_validation)

    # Persistence baseline:
    # Assume the current reading stays unchanged for 48 hours.
    baseline_predictions = validation["value"].to_numpy()

    # --------------------------------------------------
    # 9. CALCULATE OVERALL METRICS
    # --------------------------------------------------

    rf_mae, rf_rmse = calculate_metrics(
        y_validation,
        rf_predictions
    )

    baseline_mae, baseline_rmse = calculate_metrics(
        y_validation,
        baseline_predictions
    )

    print("\nOVERALL VALIDATION RESULTS")
    print("-" * 50)

    print(
        f"Persistence MAE:  {baseline_mae:.3f}"
    )

    print(
        f"Persistence RMSE: {baseline_rmse:.3f}"
    )

    print(
        f"Random Forest MAE:  {rf_mae:.3f}"
    )

    print(
        f"Random Forest RMSE: {rf_rmse:.3f}"
    )

    # --------------------------------------------------
    # 10. CITY-WISE EVALUATION
    # --------------------------------------------------

    print("\nCITY-WISE VALIDATION RESULTS")
    print("-" * 65)

    for city in sorted(validation["city"].unique()):

        city_mask = validation["city"] == city

        actual = y_validation.loc[city_mask]

        city_rf = rf_predictions[city_mask.to_numpy()]

        city_baseline = baseline_predictions[
            city_mask.to_numpy()
        ]

        city_rf_mae, city_rf_rmse = calculate_metrics(
            actual,
            city_rf
        )

        city_base_mae, city_base_rmse = calculate_metrics(
            actual,
            city_baseline
        )

        print(f"\n{city}")

        print(
            f"  Persistence MAE: {city_base_mae:.3f}"
        )

        print(
            f"  Random Forest MAE: {city_rf_mae:.3f}"
        )

        print(
            f"  Random Forest RMSE: {city_rf_rmse:.3f}"
        )

        all_metrics.append({
            "pollutant": pollutant,
            "city": city,
            "model": "Persistence",
            "MAE": city_base_mae,
            "RMSE": city_base_rmse
        })

        all_metrics.append({
            "pollutant": pollutant,
            "city": city,
            "model": "Random Forest",
            "MAE": city_rf_mae,
            "RMSE": city_rf_rmse
        })

    # Save overall metrics.
    all_metrics.append({
        "pollutant": pollutant,
        "city": "ALL",
        "model": "Persistence",
        "MAE": baseline_mae,
        "RMSE": baseline_rmse
    })

    all_metrics.append({
        "pollutant": pollutant,
        "city": "ALL",
        "model": "Random Forest",
        "MAE": rf_mae,
        "RMSE": rf_rmse
    })

    # --------------------------------------------------
    # 11. SAVE TRAINED MODEL
    # --------------------------------------------------

    model_path = MODEL_DIR / (
        "random_forest_pm25.joblib"
        if pollutant == "PM2.5"
        else "random_forest_pm10.joblib"
    )

    joblib.dump(model, model_path)

    print("\nSaved model:", model_path)


# --------------------------------------------------
# 12. SAVE VALIDATION REPORT
# --------------------------------------------------

metrics_df = pd.DataFrame(all_metrics)

report_path = REPORT_DIR / "forecasting_validation_metrics.csv"

metrics_df.to_csv(report_path, index=False)

print("\n" + "=" * 65)
print("TRAINING AND VALIDATION COMPLETE")
print("=" * 65)

print("\nSaved validation report:", report_path)
print("\nAll models trained successfully.")
