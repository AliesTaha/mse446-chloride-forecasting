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


def metric_fixture():
    return pd.DataFrame(
        {
            "station": ["a", "a", "b", "b"],
            "target": [0.0, 120.0, 121.0, 10.0],
            "persistence": [0.0, 120.0, 121.0, 10.0],
            "seasonal_median": [0.0, 120.0, 121.0, 10.0],
            "ridge": [0.0, 120.0, 121.0, 10.0],
            "boosting": [0.0, 120.0, 121.0, 10.0],
        }
    )


def test_perfect_baseline_has_no_defined_relative_improvement():
    import json

    result = summarize(metric_fixture())
    assert result["boosting_relative_mae_improvement"] is None
    assert not result["hypothesis_supported"]
    assert result["metrics"]["boosting"]["actual_exceedances"] == 1  # strictly above 120
    json.dumps(result, allow_nan=False)


def test_empty_nonfinite_and_missing_station_inputs_are_rejected():
    import pytest

    with pytest.raises(ValueError, match="empty"):
        summarize(metric_fixture().iloc[:0])
    for bad in [np.nan, np.inf, -1.0]:
        frame = metric_fixture()
        frame.loc[0, "boosting"] = bad
        with pytest.raises(ValueError, match="finite nonnegative"):
            summarize(frame)
    frame = metric_fixture()
    frame.loc[0, "station"] = None
    with pytest.raises(ValueError, match="station identifier"):
        summarize(frame)


def test_bootstrap_needs_multiple_stations_and_valid_replicates():
    import pytest

    with pytest.raises(ValueError, match="two stations"):
        cluster_interval(metric_fixture().iloc[:2], "ridge")
    for count in [0, 1, -1]:
        with pytest.raises(ValueError, match="at least two"):
            cluster_interval(metric_fixture(), "ridge", count)


def test_no_events_reports_undefined_recall_without_nan():
    frame = metric_fixture()
    frame["target"] = 1.0
    result = summarize(frame)
    assert result["metrics"]["boosting"]["recall_above_120"] is None


def test_resolved_estimator_manifest_records_scientific_defaults():
    import json

    from chloride.experiment import estimator_manifest

    record = estimator_manifest({"ridge": {"alpha": 0.1}, "boosting": {"max_leaf_nodes": 7}})
    assert record["boosting"][-1]["parameters"]["early_stopping"] is False
    assert record["boosting"][-1]["parameters"]["loss"] == "squared_error"
    assert record["ridge"][0]["parameters"]["strategy"] == "median"
    json.dumps(record, allow_nan=False)


def test_cluster_interval_preserves_visit_weighting_and_station_blocks():
    # An analytical two-station example: A has one paired error difference of
    # zero; B has three differences of ten. Two whole-station draws yield only
    # 0 (AA), 7.5 (AB or BA), or 10 (BB), with probabilities 1/4, 1/2, 1/4.
    # Equal station weighting would incorrectly report a point difference of 5.
    frame = pd.DataFrame(
        {
            "station": ["A", "B", "B", "B"],
            "target": [20.0, 20.0, 20.0, 20.0],
            "boosting": [20.0, 20.0, 20.0, 20.0],
            "ridge": [20.0, 30.0, 30.0, 30.0],
        }
    )
    result = cluster_interval(frame, "ridge")
    assert result["difference_comparator_minus_boosting"] == 7.5
    assert result["ci95_low"] == 0.0
    assert result["ci95_high"] == 10.0
    # The resampling unit is the station, not the order of rows in a CSV.
    assert cluster_interval(frame.iloc[[2, 0, 3, 1]], "ridge") == result
    # Duplicating every visit leaves this visit-weighted estimand and its
    # station-block bootstrap unchanged; it does not create new stations.
    assert cluster_interval(pd.concat([frame, frame], ignore_index=True), "ridge") == result
