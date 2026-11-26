import json

import pandas as pd
import pytest

from chloride.backtest import compare_event_decisions, event_metrics
from chloride.experiment import score
from chloride.verify_exploratory import check_predictions


@pytest.fixture
def recorded_forecasts():
    frame = pd.DataFrame(
        {
            "station": ["a", "b", "a", "b"],
            "date": pd.to_datetime(["2016-01-01", "2016-01-01", "2017-01-01", "2017-01-01"]),
            "fit_end_year": [2015, 2015, 2016, 2016],
            "target": [10.0, 150.0, 20.0, 170.0],
            "exceedance_probability": [0.1, 0.8, 0.2, 0.9],
        }
    )
    models = ["persistence", "seasonal_median", "ridge", "boosting", "boosting_absolute"]
    for model in models:
        frame[model] = [11.0, 145.0, 22.0, 160.0]
    folds = []
    for year, group in frame.groupby("fit_end_year"):
        folds.append(
            {
                "fit_end_year": int(year),
                "forecast_year": int(year + 1),
                "forecast_rows": len(group),
                "forecast_stations": group.station.nunique(),
                "regression": {name: score(group.target, group[name]) for name in models},
                "classifier": event_metrics(group.target.gt(120), group.exceedance_probability),
                "event_comparison": compare_event_decisions(group),
            }
        )
    summary = {
        "folds": folds,
        "pooled_descriptive_regression": {
            name: score(frame.target, frame[name]) for name in models
        },
        "pooled_classifier": event_metrics(frame.target.gt(120), frame.exceedance_probability),
        "pooled_event_comparison": compare_event_decisions(frame),
    }
    return frame, json.loads(json.dumps(summary))


def test_recompute_detects_changed_prediction_even_without_hash_check(recorded_forecasts):
    frame, summary = recorded_forecasts
    check_predictions(frame, summary)
    frame.loc[0, "boosting"] = 80.0
    with pytest.raises(ValueError, match=r"fold\[2015\].regression.boosting.mae"):
        check_predictions(frame, summary)


def test_recompute_detects_reassigned_fold(recorded_forecasts):
    frame, summary = recorded_forecasts
    frame.loc[0, "fit_end_year"] = 2016
    with pytest.raises(ValueError, match="year after fitting"):
        check_predictions(frame, summary)


def test_recompute_detects_missing_fold_and_probability_corruption(recorded_forecasts):
    frame, summary = recorded_forecasts
    with pytest.raises(ValueError, match="recorded folds"):
        check_predictions(frame.iloc[:2], summary)
    frame.loc[0, "exceedance_probability"] = float("nan")
    with pytest.raises(ValueError, match="Probabilities"):
        check_predictions(frame, summary)


def test_artifact_verifier_checks_hashes_and_curve(recorded_forecasts, tmp_path):
    import numpy as np
    from sklearn.metrics import precision_recall_curve

    from chloride.download import sha256_file
    from chloride.verify_exploratory import verify

    frame, summary = recorded_forecasts
    reference = tmp_path / "reference"
    reference.mkdir()
    (reference / "earlier-year-summary.json").write_text(json.dumps(summary))
    for folder in [tmp_path, reference]:
        (folder / "diagnostics-summary.json").write_text('{"rows": 4}')
    frame.to_csv(tmp_path / "earlier-year-predictions.csv", index=False)
    precision, recall, threshold = precision_recall_curve(
        frame.target.gt(120), frame.exceedance_probability
    )
    curve_path = tmp_path / "classifier-pr-curve.csv"
    curve = pd.DataFrame(
        {"precision": precision, "recall": recall, "threshold": np.r_[threshold, np.nan]}
    )
    curve.to_csv(curve_path, index=False)
    hashes = {
        name: sha256_file(tmp_path / name)
        for name in ["earlier-year-predictions.csv", "classifier-pr-curve.csv"]
    }
    summary["provenance"] = {"artifact_sha256": hashes}
    summary_path = tmp_path / "earlier-year-summary.json"
    summary_path.write_text(json.dumps(summary))
    assert verify(tmp_path, reference)["forecast_rows"] == 4
    curve.loc[0, "precision"] = 0.123
    curve.to_csv(curve_path, index=False)
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify(tmp_path, reference)
    hashes[curve_path.name] = sha256_file(curve_path)
    summary_path.write_text(json.dumps(summary))
    with pytest.raises(ValueError, match="curve disagrees"):
        verify(tmp_path, reference)
