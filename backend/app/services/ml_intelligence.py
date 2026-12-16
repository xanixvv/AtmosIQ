import csv
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
ML_DIR = BACKEND_DIR / "ml"

ARTIFACT_DIR = ML_DIR / "artifacts"
EVALUATION_DIR = ML_DIR / "evaluations"
TRAINING_DIR = ML_DIR / "training"
EVALUATION_CODE_DIR = ML_DIR / "evaluation"
PREPROCESSING_DIR = ML_DIR / "preprocessing"

FINAL_METRICS_FILE = (
    EVALUATION_DIR / "all_models_final_test_metrics.csv"
)


def list_python_files(directory: Path):
    if not directory.exists():
        return []

    return sorted(
        file.name
        for file in directory.glob("*.py")
    )


def list_csv_files(directory: Path):
    if not directory.exists():
        return []

    return sorted(
        file.name
        for file in directory.glob("*.csv")
    )


def get_model_identity(filename: str):
    name = filename.lower().replace(".joblib", "")

    pollutant = (
        "PM2.5" if "pm25" in name
        else "PM10" if "pm10" in name
        else "Unknown"
    )

    if "lightgbm" in name:
        algorithm = "LightGBM"
    elif "xgboost" in name:
        algorithm = "XGBoost"
    elif "random_forest" in name:
        algorithm = "Random Forest"
    else:
        algorithm = "Unknown"

    if "weather" in name:
        experiment = "Weather-enhanced"
    elif "original" in name:
        experiment = "Original features"
    else:
        experiment = "Standard features"

    return {
        "algorithm": algorithm,
        "pollutant": pollutant,
        "experiment": experiment,
    }


def get_model_status(pm10_model_loaded: bool):
    artifacts = []

    if ARTIFACT_DIR.exists():
        for file in sorted(ARTIFACT_DIR.glob("*.joblib")):
            identity = get_model_identity(file.name)

            is_deployed = (
                file.name == "weather_xgboost_pm10.joblib"
                and pm10_model_loaded
            )

            artifacts.append({
                "name": file.name,
                **identity,
                "artifact_available": True,
                "deployed": is_deployed,
                "size_bytes": file.stat().st_size,
            })

    deployed_count = sum(
        1 for item in artifacts if item["deployed"]
    )

    return {
        "research": {
            "training_scripts": len(
                list_python_files(TRAINING_DIR)
            ),
            "evaluation_scripts": len(
                list_python_files(EVALUATION_CODE_DIR)
            ),
            "preprocessing_scripts": len(
                list_python_files(PREPROCESSING_DIR)
            ),
            "saved_model_artifacts": len(artifacts),
            "evaluation_reports": len(
                list_csv_files(EVALUATION_DIR)
            ),
        },
        "deployment": {
            "deployed_model_count": deployed_count,
            "pm10_weather_xgboost_loaded": pm10_model_loaded,
            "forecast_inference_ready": False,
            "forecast_readiness_note": (
                "The PM10 model artifact is loaded, but "
                "production forecast inference is not yet "
                "confirmed ready with fresh compatible inputs."
            ),
        },
        "models": artifacts,
    }


def get_model_performance():
    if not FINAL_METRICS_FILE.exists():
        return {
            "status": "unavailable",
            "message": "Final-test metrics file not found.",
            "results": [],
        }

    results = []

    with FINAL_METRICS_FILE.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            results.append({
                "pollutant": row["pollutant"],
                "model": row["model"],
                "test_rows": int(row["test_rows"]),
                "MAE": float(row["MAE"]),
                "RMSE": float(row["RMSE"]),
                "R2": float(row["R2"]),
                "WAPE_percent": float(row["WAPE_percent"]),
                "Bias": float(row["Bias"]),
                "unit": "µg/m³",
            })

    comparisons = {}

    for pollutant in ("PM25", "PM10"):
        pollutant_rows = [
            row for row in results
            if row["pollutant"] == pollutant
        ]

        if not pollutant_rows:
            continue

        best_mae = min(
            pollutant_rows,
            key=lambda row: row["MAE"],
        )

        best_rmse = min(
            pollutant_rows,
            key=lambda row: row["RMSE"],
        )

        comparisons[pollutant] = {
            "best_by_MAE": best_mae["model"],
            "best_by_RMSE": best_rmse["model"],
            "models_evaluated": len(pollutant_rows),
            "test_rows": pollutant_rows[0]["test_rows"],
        }

    return {
        "status": "available",
        "evaluation_type": "final_test",
        "target_horizon": "48 hours",
        "unit": "µg/m³",
        "source_file": FINAL_METRICS_FILE.name,
        "results": results,
        "comparisons": comparisons,
        "interpretation": {
            "PM25": (
                "Persistence achieved the lowest MAE and RMSE "
                "among the evaluated PM2.5 models."
            ),
            "PM10": (
                "Weather XGBoost achieved the lowest MAE, "
                "while Original XGBoost achieved the lowest RMSE."
            ),
        },
        "note": (
            "These are offline final-test research metrics, "
            "not measurements of current live forecast accuracy."
        ),
    }


def get_experiment_inventory():
    training_scripts = list_python_files(TRAINING_DIR)
    evaluation_scripts = list_python_files(EVALUATION_CODE_DIR)
    preprocessing_scripts = list_python_files(PREPROCESSING_DIR)
    reports = list_csv_files(EVALUATION_DIR)

    return {
        "status": "available",
        "research_pipeline": [
            {
                "stage": "Data cleaning",
                "scripts": [
                    name for name in preprocessing_scripts
                    if "clean" in name.lower()
                ],
            },
            {
                "stage": "Feature engineering",
                "scripts": [
                    name for name in preprocessing_scripts
                    if "feature" in name.lower()
                    or "merge" in name.lower()
                ],
            },
            {
                "stage": "Dataset preparation and splitting",
                "scripts": [
                    name for name in preprocessing_scripts
                    if "prepare" in name.lower()
                    or "split" in name.lower()
                ],
            },
            {
                "stage": "Model training",
                "scripts": training_scripts,
            },
            {
                "stage": "Model evaluation",
                "scripts": evaluation_scripts,
            },
        ],
        "training_scripts": training_scripts,
        "evaluation_scripts": evaluation_scripts,
        "preprocessing_scripts": preprocessing_scripts,
        "evaluation_reports": reports,
        "target": "48-hour pollutant concentration forecasting",
        "pollutants": ["PM2.5", "PM10"],
        "algorithms": [
            "Persistence baseline",
            "XGBoost",
            "Weather-enhanced XGBoost",
            "LightGBM",
            "Weather-enhanced LightGBM",
        ],
        "algorithm_note": (
            "These are the algorithms represented in the integrated "
            "final-test metrics. Random Forest is not included in "
            "the final-test comparison."
        ),
        "methodology": [
            "Time-based training, validation and test splits",
            "Original versus weather-enhanced feature experiments",
            "Matched-row comparisons",
            "Persistence baseline evaluation",
            "MAE, RMSE, R², WAPE and bias metrics",
            "City-wise model evaluation",
        ],
        "note": (
            "This inventory describes copied research source files "
            "and reports. It does not claim that training was "
            "performed inside the running API."
        ),
    }