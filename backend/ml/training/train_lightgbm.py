
import joblib
import pandas as pd
import numpy as np

from pathlib import Path
from lightgbm import LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parents[1]

SPLIT_DIR = ROOT / "datasets/forecasting_splits"
WEATHER_DIR = ROOT / "datasets/forecasting_weather_splits"
MODEL_DIR = ROOT / "datasets/forecasting_model/trained_models"
REPORT_DIR = ROOT / "datasets/reports"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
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

PARAMS = {
    "n_estimators": 500,
    "learning_rate": 0.04,
    "max_depth": 7,
    "num_leaves": 31,
    "min_child_samples": 30,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 5,
    "objective": "regression",
    "verbosity": -1,
    "n_jobs": -1,
    "random_state": 42,
}


def calculate_metrics(actual, predicted):
    return {
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
    }


def build_pipeline(numeric_features, categorical_features):

    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", "passthrough", numeric_features),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                categorical_features,
            ),
        ]
    )

    return Pipeline([
        ("preprocessor", preprocessor),
        ("model", LGBMRegressor(**PARAMS)),
    ])


def train_and_evaluate(
    pollutant,
    train_df,
    val_df,
    feature_columns,
    model_label,
):

    categorical_features = ["station_id"]

    numeric_features = [
        col for col in feature_columns
        if col not in categorical_features
    ]

    X_train = train_df[feature_columns]
    y_train = train_df[TARGET]

    X_val = val_df[feature_columns]
    y_val = val_df[TARGET]

    pipeline = build_pipeline(
        numeric_features,
        categorical_features,
    )

    print(f"\nTraining {model_label}...")

    pipeline.fit(X_train, y_train)

    predictions = pipeline.predict(X_val)

    result = calculate_metrics(y_val, predictions)

    model_path = (
        MODEL_DIR / f"lightgbm_{model_label}_{pollutant}.joblib"
    )

    joblib.dump(pipeline, model_path)

    print(
        f"{model_label:20s} "
        f"MAE: {result['MAE']:.3f} | "
        f"RMSE: {result['RMSE']:.3f}"
    )

    return pipeline, predictions, result


all_results = []
city_results = []

EXCLUDED_COLUMNS = [
    "split",
    "period_start",
    "city",
    "year",
    "month_requested",
    "year_requested",
    "unit",
    "parameter_name",
    TARGET,
    "target_1h",
    "target_6h",
    "target_12h",
    "target_24h",
    "target_48h",
]

for pollutant in ["pm25", "pm10"]:

    print("\n" + "=" * 65)
    print(f"LIGHTGBM EXPERIMENT: {pollutant.upper()}")
    print("=" * 65)

    original = pd.read_csv(
        SPLIT_DIR / f"{pollutant}_splits.csv"
    )

    weather = pd.read_csv(
        WEATHER_DIR / f"{pollutant}_weather_splits.csv"
    )

    original = original.dropna(
        subset=[TARGET, "value"]
    ).copy()

    weather = weather.dropna(
        subset=[TARGET, "value"]
    ).copy()

    # Match original and weather rows exactly.
    keys = ["station_id", "period_start"]

    matching_keys = original[keys].merge(
        weather[keys],
        on=keys,
        how="inner",
        validate="one_to_one",
    )

    original = original.merge(
        matching_keys,
        on=keys,
        how="inner",
        validate="one_to_one",
    )

    weather = weather.merge(
        matching_keys,
        on=keys,
        how="inner",
        validate="one_to_one",
    )

    original_train = original[
        original["split"] == "train"
    ].copy()

    original_val = original[
        original["split"] == "validation"
    ].copy()

    weather_train = weather[
        weather["split"] == "train"
    ].copy()

    weather_val = weather[
        weather["split"] == "validation"
    ].copy()

   # Only allow numeric features and station_id.
# This prevents text metadata from entering LightGBM.

    original_features = [
        col for col in original.columns
        if (
            col not in EXCLUDED_COLUMNS
            and (
                pd.api.types.is_numeric_dtype(original[col])
                or col == "station_id"
            )
        )
    ]

    weather_features = [
        col for col in weather.columns
        if (
            col not in EXCLUDED_COLUMNS
            and (
                pd.api.types.is_numeric_dtype(weather[col])
                or col == "station_id"
            )
        )
    ]

    # Safety check: only station_id may be non-numeric.

    for name, dataframe, features in [
        ("Original", original_train, original_features),
        ("Weather", weather_train, weather_features),
    ]:

        invalid = [
            col for col in features
            if not (
                pd.api.types.is_numeric_dtype(dataframe[col])
                or col == "station_id"
            )
        ]

        if invalid:
            raise ValueError(
                f"{name} dataset has invalid features: {invalid}"
            )

    print(f"\n{name} model features:")
    print(features)

    print("\nDATASET SIZES")
    print("-----------------------------")
    print("Original train:", len(original_train))
    print("Original validation:", len(original_val))
    print("Weather train:", len(weather_train))
    print("Weather validation:", len(weather_val))

    # Train original LightGBM.
    original_model, original_pred, original_result = (
        train_and_evaluate(
            pollutant,
            original_train,
            original_val,
            original_features,
            "original",
        )
    )

    # Train weather-enhanced LightGBM.
    weather_model, weather_pred, weather_result = (
        train_and_evaluate(
            pollutant,
            weather_train,
            weather_val,
            weather_features,
            "weather",
        )
    )

    actual = original_val[TARGET].to_numpy()
    persistence = original_val["value"].to_numpy()

    persistence_result = calculate_metrics(
        actual,
        persistence,
    )

    print("\nVALIDATION COMPARISON")
    print("-----------------------------")

    results = {
        "Persistence": (persistence, persistence_result),
        "Original LightGBM": (original_pred, original_result),
        "Weather LightGBM": (weather_pred, weather_result),
    }

    for name, (_, result) in results.items():

        print(
            f"{name:22s} "
            f"MAE: {result['MAE']:.3f} | "
            f"RMSE: {result['RMSE']:.3f}"
        )

        all_results.append({
            "pollutant": pollutant.upper(),
            "model": name,
            **result,
        })

    print("\nCITY-WISE MAE")
    print("-----------------------------")

    for city in sorted(original_val["city"].unique()):

        mask = (
            original_val["city"].to_numpy() == city
        )

        city_actual = actual[mask]

        original_city = calculate_metrics(
            city_actual,
            original_pred[mask],
        )

        weather_city = calculate_metrics(
            city_actual,
            weather_pred[mask],
        )

        print(
            f"{city:15s} "
            f"Original: {original_city['MAE']:8.3f} | "
            f"Weather: {weather_city['MAE']:8.3f}"
        )

        for name, result in [
            ("Original LightGBM", original_city),
            ("Weather LightGBM", weather_city),
        ]:

            city_results.append({
                "pollutant": pollutant.upper(),
                "city": city,
                "model": name,
                **result,
            })


pd.DataFrame(all_results).to_csv(
    REPORT_DIR / "lightgbm_validation_comparison.csv",
    index=False,
)

pd.DataFrame(city_results).to_csv(
    REPORT_DIR / "lightgbm_city_validation_comparison.csv",
    index=False,
)

print("\n" + "=" * 65)
print("LIGHTGBM TRAINING COMPLETED")
print("=" * 65)

print(
    "\nSaved: datasets/reports/lightgbm_validation_comparison.csv"
)
