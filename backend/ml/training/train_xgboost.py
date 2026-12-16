
import pandas as pd
import numpy as np
import joblib

from pathlib import Path
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor


INPUT_DIR = Path("datasets/forecasting_splits")
MODEL_DIR = Path("datasets/forecasting_model/trained_models")
REPORT_DIR = Path("datasets/reports")

MODEL_DIR.mkdir(parents=True, exist_ok=True)

FILES = {
    "PM2.5": "pm25_splits.csv",
    "PM10": "pm10_splits.csv"
}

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


def metrics(actual, predicted):
    mae = mean_absolute_error(actual, predicted)
    rmse = np.sqrt(mean_squared_error(actual, predicted))
    return mae, rmse


all_results = []

for pollutant, filename in FILES.items():

    print("\n" + "=" * 60)
    print("XGBOOST:", pollutant)
    print("=" * 60)

    data = pd.read_csv(INPUT_DIR / filename)

    data = data.dropna(
        subset=[TARGET] + NUMERIC_FEATURES + CATEGORICAL_FEATURES
    ).copy()

    train = data[data["split"] == "train"]
    validation = data[data["split"] == "validation"]

    X_train = train[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y_train = train[TARGET]

    X_val = validation[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y_val = validation[TARGET]

    # Encode station IDs and retain numeric features.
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
                "xgboost",
                XGBRegressor(
                    n_estimators=400,
                    max_depth=5,
                    learning_rate=0.05,
                    subsample=0.8,
                    colsample_bytree=0.8,
                    min_child_weight=5,
                    reg_lambda=5,
                    objective="reg:squarederror",
                    eval_metric="mae",
                    tree_method="hist",
                    n_jobs=-1,
                    random_state=42
                )
            )
        ]
    )

    print("Training XGBoost...")
    model.fit(X_train, y_train)

    predictions = model.predict(X_val)
    persistence = validation["value"].to_numpy()

    # Load the corresponding Random Forest model.
    rf_path = MODEL_DIR / (
        "random_forest_pm25.joblib"
        if pollutant == "PM2.5"
        else "random_forest_pm10.joblib"
    )

    rf_model = joblib.load(rf_path)
    rf_predictions = rf_model.predict(X_val)

    print("\nOVERALL VALIDATION COMPARISON")

    model_predictions = {
        "Persistence": persistence,
        "Random Forest": rf_predictions,
        "XGBoost": predictions
    }

    for model_name, prediction in model_predictions.items():

        mae, rmse = metrics(y_val, prediction)

        print(
            f"{model_name:15} "
            f"MAE: {mae:8.3f} | RMSE: {rmse:8.3f}"
        )

        all_results.append({
            "pollutant": pollutant,
            "city": "ALL",
            "model": model_name,
            "MAE": mae,
            "RMSE": rmse
        })

    print("\nCITY-WISE XGBOOST RESULTS")

    for city in sorted(validation["city"].unique()):

        mask = validation["city"] == city

        actual = y_val.loc[mask]
        city_predictions = predictions[mask.to_numpy()]

        mae, rmse = metrics(actual, city_predictions)

        print(
            f"{city:12} "
            f"MAE: {mae:8.3f} | RMSE: {rmse:8.3f}"
        )

        all_results.append({
            "pollutant": pollutant,
            "city": city,
            "model": "XGBoost",
            "MAE": mae,
            "RMSE": rmse
        })

    model_path = MODEL_DIR / (
        "xgboost_pm25.joblib"
        if pollutant == "PM2.5"
        else "xgboost_pm10.joblib"
    )

    joblib.dump(model, model_path)

    print("\nSaved:", model_path)


results = pd.DataFrame(all_results)

report_path = REPORT_DIR / "model_comparison_validation.csv"
results.to_csv(report_path, index=False)

print("\n" + "=" * 60)
print("XGBOOST TRAINING COMPLETE")
print("=" * 60)
print("Comparison report:", report_path)
