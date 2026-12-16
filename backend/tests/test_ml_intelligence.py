
from app.services.ml_intelligence import (
    get_model_status,
    get_model_performance,
    get_experiment_inventory,
)


def test_model_status():
    result = get_model_status(pm10_model_loaded=True)

    assert result["research"]["saved_model_artifacts"] == 10
    assert result["research"]["training_scripts"] == 4
    assert result["research"]["evaluation_scripts"] == 2
    assert result["research"]["preprocessing_scripts"] == 6
    assert result["deployment"]["deployed_model_count"] == 1


def test_model_performance():
    result = get_model_performance()

    assert result["status"] == "available"
    assert len(result["results"]) == 10

    assert (
        result["comparisons"]["PM25"]["best_by_MAE"]
        == "Persistence"
    )

    assert (
        result["comparisons"]["PM10"]["best_by_MAE"]
        == "Weather XGBoost"
    )

    assert (
        result["comparisons"]["PM10"]["best_by_RMSE"]
        == "Original XGBoost"
    )


def test_experiment_inventory():
    result = get_experiment_inventory()

    assert result["status"] == "available"
    assert len(result["training_scripts"]) == 4
    assert len(result["evaluation_scripts"]) == 2
    assert len(result["preprocessing_scripts"]) == 6
    assert len(result["evaluation_reports"]) == 10
