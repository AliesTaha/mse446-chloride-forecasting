import numpy as np
import pandas as pd

from chloride.experiment import cluster_interval, median_predict, summarize


def test_median_baseline_is_training_only_with_season_fallback():
    train = pd.DataFrame(
        {"station": ["a", "a", "b"], "season": ["DJF", "DJF", "JJA"], "target": [10.0, 20.0, 99.0]}
    )
    query = pd.DataFrame(
        {"station": ["a", "a"], "season": ["DJF", "SON"], "target": [999.0, 999.0]}
    )
    assert median_predict(train, query).tolist() == [15.0, 15.0]


def test_paired_cluster_interval_and_event_counts():
    d = pd.DataFrame(
        {
            "station": ["a", "a", "b", "b"],
            "target": [100.0, 130.0, 140.0, 80.0],
            "boosting": [100.0, 130.0, 140.0, 80.0],
            "ridge": [110.0, 140.0, 150.0, 90.0],
            "persistence": [110.0, 140.0, 150.0, 90.0],
            "seasonal_median": [110.0, 140.0, 150.0, 90.0],
        }
    )
    result = cluster_interval(d, "ridge", 100)
    assert result["ci95_low"] == result["ci95_high"] == 10.0
    metrics = summarize(d)
    assert metrics["hypothesis_supported"]
    assert metrics["metrics"]["boosting"]["actual_exceedances"] == 2
    assert metrics["metrics"]["boosting"]["recall_above_120"] == 1.0
    assert np.isfinite(metrics["metrics"]["ridge"]["macro_station_mae"])


def test_unknown_model_name_fails_instead_of_training_another_algorithm():
    import pytest

    from chloride.experiment import make_model

    with pytest.raises(ValueError, match="Unknown model"):
        make_model("ridgge", {"alpha": 1})
