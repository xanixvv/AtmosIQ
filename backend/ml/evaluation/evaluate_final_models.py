
import joblib
import pandas as pd
import numpy as np

from pathlib import Path
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parents[1]

MODEL_DIR = ROOT / "datasets/forecasting_model/trained_models"
SPLIT_DIR = ROOT / "datasets/forecasting_splits"
WEATHER_DIR = ROOT / "datasets/forecasting_weather_splits"
REPORT_DIR = ROOT / "datasets/reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

TARGET = "target_48h"

WEATHER_COLUMNS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_sin",
    "wind_direction_cos",
    "pressure_msl",
]


def metrics(y_true, y_pred):
    return {
        "MAE": mean_absolute_error(y_true, y_pred),
        "RMSE": np.sqrt(mean_squared_error(y_true, y_pred)),
    }


all_results = []

for pollutant in ["pm25", "pm10"]:

    print("\n" + "=" * 65)
    print(f"FINAL TEST EVALUATION: {pollutant.upper()}")
    print("=" * 65)

    original_path = SPLIT_DIR / f"{pollutant}_splits.csv"
    weather_path = WEATHER_DIR / f"{pollutant}_weather_splits.csv"

    original = pd.read_csv(original_path)
    weather = pd.read_csv(weather_path)

    original_test = original[
        original["split"] == "test"
    ].copy()

    weather_test = weather[
        weather["split"] == "test"
    ].copy()

    # Use the same evaluation rows for every model.
    original_test = original_test.dropna(
        subset=[TARGET, "value"]
    )

    weather_test = weather_test.dropna(
        subset=[TARGET, "value"]
    )

    keys = ["station_id", "period_start"]

    original_test = original_test.merge(
        weather_test[keys],
        on=keys,
        how="inner",
        validate="one_to_one"
    )

    weather_test = weather_test.merge(
        original_test[keys],
        on=keys,
        how="inner",
        validate="one_to_one"
    )

    y_true = original_test[TARGET].to_numpy()

    original_model = joblib.load(
        MODEL_DIR / f"original_xgboost_{pollutant}.joblib"
    )

    weather_model = joblib.load(
        MODEL_DIR / f"weather_xgboost_{pollutant}.joblib"
    )

    # Recreate the original model's feature columns.
    original_excluded = [
        "split", "period_start", "city",
        "year", 
        "unit", TARGET,
        "target_1h", "target_6h",
        "target_12h", "target_24h",
        "target_48h",
    ]

    original_features = [
        c for c in original_test.columns
        if c not in original_excluded
    ]

    weather_excluded = original_excluded

    weather_features = [
        c for c in weather_test.columns
        if c not in weather_excluded
    ]

    X_original = original_test[original_features]
    X_weather = weather_test[weather_features]

    original_predictions = original_model.predict(X_original)
    weather_predictions = weather_model.predict(X_weather)

    persistence_predictions = original_test["value"].to_numpy()

    predictions = {
        "Persistence": persistence_predictions,
        "Original XGBoost": original_predictions,
        "Weather XGBoost": weather_predictions,
    }

    print(f"Test rows: {len(y_true)}")
    print("\nOVERALL TEST METRICS")
    print("-" * 45)

    for model_name, prediction in predictions.items():

        result = metrics(y_true, prediction)

        print(
            f"{model_name:22s} "
            f"MAE: {result['MAE']:8.3f} | "
            f"RMSE: {result['RMSE']:8.3f}"
        )

        all_results.append({
            "pollutant": pollutant.upper(),
            "model": model_name,
            **result,
            "test_rows": len(y_true),
        })

    # City-wise comparison
    print("\nCITY-WISE MAE")
    print("-" * 45)

    city_results = []

    for city in sorted(original_test["city"].dropna().unique()):

        mask = original_test["city"].to_numpy() == city

        for model_name, prediction in predictions.items():

            result = metrics(
                y_true[mask],
                prediction[mask]
            )

            city_results.append({
                "pollutant": pollutant.upper(),
                "city": city,
                "model": model_name,
                **result,
                "test_rows": int(mask.sum()),
            })

        print(
            f"{city:15s} "
            f"Original: {metrics(y_true[mask], original_predictions[mask])['MAE']:8.3f} | "
            f"Weather: {metrics(y_true[mask], weather_predictions[mask])['MAE']:8.3f}"
        )

    pd.DataFrame(city_results).to_csv(
        REPORT_DIR / f"{pollutant}_final_test_city_metrics.csv",
        index=False
    )


results_df = pd.DataFrame(all_results)

results_df.to_csv(
    REPORT_DIR / "final_test_model_comparison.csv",
    index=False
)

print("\n" + "=" * 65)
print("FINAL TEST EVALUATION COMPLETED")
print("=" * 65)

print(results_df.to_string(index=False))

print(
    "\nSaved: datasets/reports/final_test_model_comparison.csv"
)
