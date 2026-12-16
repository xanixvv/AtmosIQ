
import joblib
import numpy as np
import pandas as pd

from pathlib import Path
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

ROOT = Path(__file__).resolve().parents[1]

MODEL_DIR = ROOT / "datasets/forecasting_model/trained_models"
SPLIT_DIR = ROOT / "datasets/forecasting_splits"
WEATHER_DIR = ROOT / "datasets/forecasting_weather_splits"
REPORT_DIR = ROOT / "datasets/reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

TARGET = "target_48h"
KEYS = ["station_id", "period_start"]


def calculate_metrics(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    errors = predicted - actual

    mae = mean_absolute_error(actual, predicted)
    rmse = np.sqrt(mean_squared_error(actual, predicted))
    r2 = r2_score(actual, predicted)

    denominator = np.sum(np.abs(actual))

    wape = (
        np.sum(np.abs(errors)) / denominator * 100
        if denominator != 0 else np.nan
    )

    bias = np.mean(errors)

    return {
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "WAPE_percent": wape,
        "Bias": bias,
    }


overall_results = []
city_results = []

for pollutant in ["pm25", "pm10"]:

    print("\n" + "=" * 70)
    print(f"FINAL MODEL COMPARISON: {pollutant.upper()}")
    print("=" * 70)

    original = pd.read_csv(
        SPLIT_DIR / f"{pollutant}_splits.csv"
    )

    weather = pd.read_csv(
        WEATHER_DIR / f"{pollutant}_weather_splits.csv"
    )

    original = original[
        original["split"] == "test"
    ].dropna(subset=[TARGET, "value"]).copy()

    weather = weather[
        weather["split"] == "test"
    ].dropna(subset=[TARGET, "value"]).copy()

    # Match the exact same observations.
    matched = original[KEYS].merge(
        weather[KEYS],
        on=KEYS,
        how="inner",
        validate="one_to_one",
    )

    original = original.merge(
        matched,
        on=KEYS,
        how="inner",
        validate="one_to_one",
    )

    weather = weather.merge(
        matched,
        on=KEYS,
        how="inner",
        validate="one_to_one",
    )

    # Sort both datasets identically.
    original = original.sort_values(KEYS).reset_index(drop=True)
    weather = weather.sort_values(KEYS).reset_index(drop=True)

    if not original[KEYS].equals(weather[KEYS]):
        raise ValueError("Original and weather test rows do not match.")

    actual = original[TARGET].to_numpy()
    persistence = original["value"].to_numpy()

    models = {
        "Original XGBoost": (
            "original_xgboost",
            original,
        ),
        "Weather XGBoost": (
            "weather_xgboost",
            weather,
        ),
        "Original LightGBM": (
            "lightgbm_original",
            original,
        ),
        "Weather LightGBM": (
            "lightgbm_weather",
            weather,
        ),
    }

    predictions = {
        "Persistence": persistence,
    }

    for display_name, (filename_prefix, dataframe) in models.items():

        model_path = (
            MODEL_DIR /
            f"{filename_prefix}_{pollutant}.joblib"
        )

        model = joblib.load(model_path)

        # Use the exact feature names and order used during training.
        feature_names = list(model.feature_names_in_)

        X = dataframe[feature_names]

        predictions[display_name] = model.predict(X)

    print(f"\nMatched test observations: {len(actual)}")

    print("\nOVERALL TEST METRICS")
    print("-" * 70)

    for model_name, predicted in predictions.items():

        result = calculate_metrics(actual, predicted)

        print(
            f"{model_name:22s} "
            f"MAE: {result['MAE']:8.3f} | "
            f"RMSE: {result['RMSE']:8.3f} | "
            f"R2: {result['R2']:7.3f} | "
            f"WAPE: {result['WAPE_percent']:7.2f}%"
        )

        overall_results.append({
            "pollutant": pollutant.upper(),
            "model": model_name,
            "test_rows": len(actual),
            **result,
        })

    print("\nCITY-WISE TEST MAE")
    print("-" * 70)

    for city in sorted(original["city"].dropna().unique()):

        mask = original["city"].to_numpy() == city
        city_actual = actual[mask]

        for model_name, predicted in predictions.items():

            result = calculate_metrics(
                city_actual,
                predicted[mask],
            )

            city_results.append({
                "pollutant": pollutant.upper(),
                "city": city,
                "model": model_name,
                "test_rows": int(mask.sum()),
                **result,
            })

        print(f"\n{city}")

        for model_name, predicted in predictions.items():

            result = calculate_metrics(
                city_actual,
                predicted[mask],
            )

            print(
                f"  {model_name:22s} "
                f"MAE: {result['MAE']:.3f}"
            )


pd.DataFrame(overall_results).to_csv(
    REPORT_DIR / "all_models_final_test_metrics.csv",
    index=False,
)

pd.DataFrame(city_results).to_csv(
    REPORT_DIR / "all_models_city_final_test_metrics.csv",
    index=False,
)

print("\n" + "=" * 70)
print("ALL MODEL TEST EVALUATIONS COMPLETED")
print("=" * 70)

print(
    "\nSaved reports:"
    "\n- all_models_final_test_metrics.csv"
    "\n- all_models_city_final_test_metrics.csv"
)
