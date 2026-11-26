import numpy as np
import pandas as pd
import pytest

from chloride.backtest import event_metrics, temporal_fold


def test_fold_eligibility_ignores_later_monitoring_history():
    rows = []
    for station, dates in [
        ("early", pd.date_range("2014-01-01", periods=30, freq="20D")),
        ("late", pd.date_range("2016-01-01", periods=30, freq="10D")),
    ]:
        for date in dates:
            rows.append(
                {
                    "station": station,
                    "date": date,
                    "year": date.year,
                    "target": 10.0,
                    "latitude": 43.0,
                    "longitude": -80.0,
                    "censored": False,
                }
            )
    # Add forecast visits for the eligible station.
    rows.append({**rows[0], "date": pd.Timestamp("2016-02-01"), "year": 2016})
    train, test, stations = temporal_fold(pd.DataFrame(rows), 2015)
    assert stations == ["early"]
    assert train.date.max() < test.date.min()
    assert test.station.eq("early").all()


def test_event_metrics_are_probabilistic_and_threshold_is_explicit():
    result = event_metrics([False, True, True], [0.1, 0.5, 0.4])
    assert result["true_positive"] == 1
    assert result["false_negative"] == 1
    assert result["threshold"] == 0.5
    assert result["brier_score"] == pytest.approx((0.01 + 0.25 + 0.36) / 3)
    assert event_metrics([False, False], [0.1, 0.2])["average_precision"] is None
    with pytest.raises(ValueError, match="Probabilities"):
        event_metrics([True], [np.nan])


def test_classifier_and_regressors_share_cohort_and_distinct_threshold_rules():
    from chloride.backtest import compare_event_decisions

    frame = pd.DataFrame(
        {"target": [120.0, 121.0, 10.0], "exceedance_probability": [0.5, 0.8, 0.1]}
    )
    for name in ["persistence", "seasonal_median", "ridge", "boosting", "boosting_absolute"]:
        frame[name] = [120.0, 121.0, 10.0]
    comparison = compare_event_decisions(frame)
    assert comparison["boosting"]["false_positive"] == 0
    assert comparison["classifier"]["false_positive"] == 1
    assert all(row["visits"] == 3 and row["events"] == 1 for row in comparison.values())
