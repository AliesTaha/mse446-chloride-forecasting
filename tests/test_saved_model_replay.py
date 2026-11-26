"""Analytical serialization/clipping and feature-cohort mismatch checks."""

import importlib.util
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression

from chloride.data import FEATURES

spec = importlib.util.spec_from_file_location(
    "saved_model_audit", Path(__file__).resolve().parents[1] / "scripts/audit_saved_models.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def example():
    frame = pd.DataFrame({name: np.arange(4, dtype=float) for name in FEATURES})
    frame["station"] = "A"
    frame["date"] = pd.date_range("2023-01-01", periods=4)
    frame["year"] = 2023
    frame["target"] = [0.0, 0.0, 0.0, 1.0]
    return frame


def test_reload_preserves_documented_clipping(tmp_path):
    frame = example()
    # The underlying line is x-2. Negative raw values must be clipped, not
    # compared directly with the physically nonnegative saved predictions.
    model = LinearRegression().fit(frame[FEATURES], [-2.0, -1.0, 0.0, 1.0])
    path = tmp_path / "trusted-test-model.joblib"
    joblib.dump(model, path)
    frame["ridge"] = [0.0, 0.0, 0.0, 1.0]
    result = audit.replay_model(joblib.load(path), frame, "ridge")
    assert result["rows"] == 4
    assert result["negative_raw_predictions_clipped"] >= 2
    assert result["maximum_absolute_difference"] < 1e-12
    frame.loc[3, "ridge"] = 2
    with pytest.raises(ValueError, match="predictions differ"):
        audit.replay_model(model, frame, "ridge")


def test_feature_order_is_checked_before_predicting():
    frame = example()
    model = LinearRegression().fit(frame[list(reversed(FEATURES))], [1, 2, 3, 4])
    with pytest.raises(ValueError, match="feature names/order"):
        audit.replay_model(model, frame, "ridge")


@pytest.mark.parametrize("change", [None, "missing", "target", "duplicate"])
def test_exact_saved_prediction_cohort(change):
    features = example()
    pred = features[["station", "date", "target"]].copy()
    if change is None:
        assert len(audit.align_test_features(features, pred)) == 4
        return
    if change == "missing":
        pred = pred.iloc[1:]
    elif change == "target":
        pred.loc[0, "target"] = 1
    else:
        pred = pd.concat([pred, pred.iloc[:1]], ignore_index=True)
    with pytest.raises((ValueError, pd.errors.MergeError)):
        audit.align_test_features(features, pred)
