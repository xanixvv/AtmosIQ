
import pandas as pd
import numpy as np
import joblib

from pathlib import Path

from xgboost import XGBRegressor

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline

from sklearn.metrics import mean_absolute_error, mean_squared_error


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

ORIGINAL_DIR = Path("datasets/forecasting_splits")

WEATHER_DIR = Path("datasets/forecasting_weather_splits")

MODEL_DIR = Path("datasets/forecasting_model/trained_models")
MODEL_DIR.mkdir(parents=True, exist_ok=True)

REPORT_DIR = Path("datasets/reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

TARGET = "target_48h"

WEATHER_FEATURES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_sin",
    "wind_direction_cos",
    "pressure_msl",
]

# Same XGBoost configuration as our original experiment.
XGB_PARAMETERS = {
    "n_estimators": 400,
    "max_depth": 5,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "min_child_weight": 5,
    "reg_lambda": 5,
    "objective": "reg:squarederror",
    "eval_metric": "mae",
    "tree_method": "hist",
    "n_jobs": -1,
    "random_state": 42,
}


# --------------------------------------------------
# HELPER: BUILD MODEL PIPELINE
# --------------------------------------------------

def build_pipeline(numeric_features):

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "numeric",
                "passthrough",
                numeric_features
            ),
            (
                "station",
                OneHotEncoder(handle_unknown="ignore"),
                ["station_id"]
            )
        ]
    )

    model = XGBRegressor(**XGB_PARAMETERS)

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", model)
        ]
    )

    return pipeline


# --------------------------------------------------
# HELPER: EVALUATE MODEL
# --------------------------------------------------

def evaluate(y_true, predictions):

    mae = mean_absolute_error(
        y_true,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_true,
            predictions
        )
    )

    return mae, rmse


# --------------------------------------------------
# TRAIN BOTH POLLUTANTS
# --------------------------------------------------

all_results = []

for pollutant in ["pm25", "pm10"]:

    print("\n" + "=" * 65)
    print(f"WEATHER-ENHANCED XGBOOST: {pollutant.upper()}")
    print("=" * 65)

    # Load original and weather-enhanced datasets.
    original = pd.read_csv(
        ORIGINAL_DIR / f"{pollutant}_splits.csv"
    )

    enhanced = pd.read_csv(
        WEATHER_DIR / f"{pollutant}_weather_splits.csv"
    )

    # Identify numeric pollution/time features.
    excluded_columns = {
        "period_start",
        "city",
        "pollutant",
        "split",
        TARGET,
        "target_1h",
        "target_6h",
        "target_12h",
        "target_24h",
        "target_48h",
    }

    original_numeric = [
        col for col in original.select_dtypes(
            include=np.number
        ).columns
        if col not in excluded_columns
    ]

    weather_numeric = original_numeric + WEATHER_FEATURES

   
# Keep only rows with:
# 1. A valid 48-hour prediction target.
# 2. A valid current pollution value.
#
# This is necessary because the Persistence baseline
# uses the current pollution value as its prediction.

    original = original.dropna(
        subset=[TARGET, "value"]
    ).copy()

    enhanced = enhanced.dropna(
        subset=[TARGET, "value"]
    ).copy()


    # Separate training and validation data.
    original_train = original[
        original["split"] == "train"
    ]

    original_val = original[
        original["split"] == "validation"
    ]

    weather_train = enhanced[
        enhanced["split"] == "train"
    ]

    weather_val = enhanced[
        enhanced["split"] == "validation"
    ]

    # Check that both experiments use identical rows.
    original_train_keys = set(
        zip(
            original_train["station_id"],
            original_train["period_start"]
        )
    )

    weather_train_keys = set(
        zip(
            weather_train["station_id"],
            weather_train["period_start"]
        )
    )

    original_val_keys = set(
        zip(
            original_val["station_id"],
            original_val["period_start"]
        )
    )

    weather_val_keys = set(
        zip(
            weather_val["station_id"],
            weather_val["period_start"]
        )
    )

    if original_train_keys != weather_train_keys:
        raise ValueError(
            "Training rows differ between experiments."
        )

    if original_val_keys != weather_val_keys:
        raise ValueError(
            "Validation rows differ between experiments."
        )

    print("\nDATASET SIZES")
    print("-------------")
    print("Training rows:", len(original_train))
    print("Validation rows:", len(original_val))

    # --------------------------------------------------
    # EXPERIMENT 1: ORIGINAL XGBOOST
    # --------------------------------------------------

    print("\nTraining original XGBoost...")

    original_model = build_pipeline(
        original_numeric
    )

    original_model.fit(
        original_train[
            original_numeric + ["station_id"]
        ],
        original_train[TARGET]
    )

    original_predictions = original_model.predict(
        original_val[
            original_numeric + ["station_id"]
        ]
    )

    original_mae, original_rmse = evaluate(
        original_val[TARGET],
        original_predictions
    )

    # --------------------------------------------------
    # EXPERIMENT 2: WEATHER-ENHANCED XGBOOST
    # --------------------------------------------------

    print("\nTraining weather-enhanced XGBoost...")

    weather_model = build_pipeline(
        weather_numeric
    )

    weather_model.fit(
        weather_train[
            weather_numeric + ["station_id"]
        ],
        weather_train[TARGET]
    )

    weather_predictions = weather_model.predict(
        weather_val[
            weather_numeric + ["station_id"]
        ]
    )

    weather_mae, weather_rmse = evaluate(
        weather_val[TARGET],
        weather_predictions
    )

    # --------------------------------------------------
    # BASELINE: PERSISTENCE
    # --------------------------------------------------

    persistence_predictions = original_val["value"]

    persistence_mae, persistence_rmse = evaluate(
        original_val[TARGET],
        persistence_predictions
    )

    # --------------------------------------------------
    # RESULTS
    # --------------------------------------------------

    results = [
        {
            "pollutant": pollutant.upper(),
            "model": "Persistence",
            "MAE": persistence_mae,
            "RMSE": persistence_rmse,
        },
        {
            "pollutant": pollutant.upper(),
            "model": "Original XGBoost",
            "MAE": original_mae,
            "RMSE": original_rmse,
        },
        {
            "pollutant": pollutant.upper(),
            "model": "Weather XGBoost",
            "MAE": weather_mae,
            "RMSE": weather_rmse,
        },
    ]

    all_results.extend(results)

    print("\nVALIDATION COMPARISON")
    print("---------------------")

    for result in results:
        print(
            f"{result['model']:22s}"
            f" MAE: {result['MAE']:8.3f}"
            f" | RMSE: {result['RMSE']:8.3f}"
        )

    # --------------------------------------------------
    # IMPROVEMENT CALCULATION
    # --------------------------------------------------

    mae_improvement = (
        (original_mae - weather_mae)
        / original_mae
    ) * 100

    rmse_improvement = (
        (original_rmse - weather_rmse)
        / original_rmse
    ) * 100

    print("\nWEATHER MODEL IMPROVEMENT")
    print("-------------------------")
    print(f"MAE improvement:  {mae_improvement:+.2f}%")
    print(f"RMSE improvement: {rmse_improvement:+.2f}%")

    # --------------------------------------------------
    # CITY-WISE COMPARISON
    # --------------------------------------------------

    print("\nCITY-WISE MAE COMPARISON")
    print("------------------------")

    city_results = []

    validation_results = original_val[
        ["station_id", "city", TARGET, "value"]
    ].copy()

    validation_results["original_prediction"] = (
        original_predictions
    )

    validation_results["weather_prediction"] = (
        weather_predictions
    )

    for city, group in validation_results.groupby("city"):

        original_city_mae = mean_absolute_error(
            group[TARGET],
            group["original_prediction"]
        )

        weather_city_mae = mean_absolute_error(
            group[TARGET],
            group["weather_prediction"]
        )

        city_results.append({
            "pollutant": pollutant.upper(),
            "city": city,
            "original_MAE": original_city_mae,
            "weather_MAE": weather_city_mae,
            "improvement_percent": (
                (original_city_mae - weather_city_mae)
                / original_city_mae
            ) * 100
        })

        print(
            f"{city:12s}"
            f" Original: {original_city_mae:8.3f}"
            f" | Weather: {weather_city_mae:8.3f}"
        )

    # Save city-wise results.
    city_report = pd.DataFrame(city_results)

    city_report.to_csv(
        REPORT_DIR / f"{pollutant}_weather_city_comparison.csv",
        index=False
    )

    # --------------------------------------------------
    # SAVE MODELS
    # --------------------------------------------------

    joblib.dump(
        original_model,
        MODEL_DIR / f"original_xgboost_{pollutant}.joblib"
    )

    joblib.dump(
        weather_model,
        MODEL_DIR / f"weather_xgboost_{pollutant}.joblib"
    )

    print("\nModels saved successfully.")


# --------------------------------------------------
# SAVE FINAL COMPARISON REPORT
# --------------------------------------------------

final_report = pd.DataFrame(all_results)

report_path = (
    REPORT_DIR / "weather_xgboost_comparison.csv"
)

final_report.to_csv(
    report_path,
    index=False
)

print("\n" + "=" * 65)
print("FINAL WEATHER MODEL COMPARISON")
print("=" * 65)

print(
    final_report.to_string(
        index=False,
        formatters={
            "MAE": "{:.3f}".format,
            "RMSE": "{:.3f}".format,
        }
    )
)

print("\nSaved report:", report_path)

print("\nWEATHER-ENHANCED TRAINING COMPLETED!")
