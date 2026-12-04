"""Matched-cohort metrics and paired station-bootstrap uncertainty."""

from numbers import Integral
import numpy as np
import pandas as pd

SEED = 446
from .modeling import score


def validate_predictions(pred: pd.DataFrame, models: list[str]) -> None:
    """Reject silent row loss and undefined metric inputs before computing results."""
    required = {"station", "target", *models}
    missing = required.difference(pred.columns)
    if missing:
        raise ValueError(f"Missing prediction columns: {sorted(missing)}")
    if pred.empty:
        raise ValueError("Cannot evaluate an empty prediction cohort")
    if pred.station.isna().any():
        raise ValueError("Every prediction must have a station identifier")
    numeric = pred[["target", *models]].to_numpy(dtype=float)
    if not np.isfinite(numeric).all() or (numeric < 0).any():
        raise ValueError(
            "Targets and predictions must be finite nonnegative concentrations"
        )
    if "date" in pred and pred.duplicated(["station", "date"]).any():
        raise ValueError("Prediction cohort contains duplicate station/date visits")


def cluster_interval(pred, comparator, n_boot=2000):
    """Resample whole stations; preserve paired errors and within-station dependence."""
    validate_predictions(pred, [comparator, "boosting"])
    if isinstance(n_boot, bool) or not isinstance(n_boot, Integral):
        raise TypeError("n_boot must be an integer of at least two")
    if n_boot < 2:
        raise ValueError("n_boot must be at least two")
    if pred.station.nunique() < 2:
        raise ValueError("Station-cluster uncertainty requires at least two stations")
    temp = pred.assign(
        delta=np.abs(pred[comparator] - pred.target)
        - np.abs(pred.boosting - pred.target)
    )
    grouped = temp.groupby("station").delta.agg(["sum", "count"])
    rng = np.random.default_rng(SEED)
    indices = rng.integers(0, len(grouped), size=(n_boot, len(grouped)))
    values = grouped["sum"].to_numpy()[indices].sum(axis=1) / grouped[
        "count"
    ].to_numpy()[indices].sum(axis=1)
    return {
        "difference_comparator_minus_boosting": float(temp.delta.mean()),
        "ci95_low": float(np.quantile(values, 0.025)),
        "ci95_high": float(np.quantile(values, 0.975)),
        "bootstrap_replicates": n_boot,
    }


def summarize(pred):
    validate_predictions(pred, ["persistence", "seasonal_median", "ridge", "boosting"])
    metrics = {}
    for name in ["persistence", "seasonal_median", "ridge", "boosting"]:
        y, p = pred.target.to_numpy(), pred[name].to_numpy()
        truth, alarm = y > 120, p > 120
        tp, fp, fn = (
            int((truth & alarm).sum()),
            int((~truth & alarm).sum()),
            int((truth & ~alarm).sum()),
        )
        metrics[name] = {
            **score(y, p),
            "macro_station_mae": float(
                pd.Series(np.abs(y - p)).groupby(pred.station.to_numpy()).mean().mean()
            ),
            "precision_above_120": tp / (tp + fp) if tp + fp else None,
            "recall_above_120": tp / (tp + fn) if tp + fn else None,
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "actual_exceedances": int(truth.sum()),
            "predicted_exceedances": int(alarm.sum()),
        }
    strongest = min(
        ["persistence", "seasonal_median", "ridge"], key=lambda n: metrics[n]["mae"]
    )
    intervals = {
        name: cluster_interval(pred, name)
        for name in ["persistence", "seasonal_median", "ridge"]
    }
    baseline_mae = metrics[strongest]["mae"]
    # Relative improvement has no meaningful denominator when a comparator is perfect.
    improvement = (
        (1 - metrics["boosting"]["mae"] / baseline_mae) if baseline_mae > 0 else None
    )
    return {
        "rows": len(pred),
        "stations": pred.station.nunique(),
        "metrics": metrics,
        "strongest_test_comparator": strongest,
        "boosting_relative_mae_improvement": improvement,
        "paired_station_intervals": intervals,
        "hypothesis_supported": bool(
            improvement is not None
            and improvement >= 0.05
            and intervals[strongest]["ci95_low"] > 0
        ),
    }
