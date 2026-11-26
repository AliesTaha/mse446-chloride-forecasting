"""Reconcile exploratory predictions with their summary and frozen reference.

This verifies reproducibility, not independence from the original test inspection.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve

from chloride.backtest import compare_event_decisions, event_metrics
from chloride.download import sha256_file
from chloride.experiment import score, validate_predictions
from chloride.verify import compare_values


def check_predictions(pred: pd.DataFrame, summary: dict) -> None:
    models = list(summary["pooled_descriptive_regression"])
    validate_predictions(pred, models)
    if pred.date.isna().any() or pred.fit_end_year.isna().any():
        raise ValueError("Every exploratory visit needs a date and fitting year")
    if not pred.date.dt.year.eq(pred.fit_end_year + 1).all():
        raise ValueError("Exploratory predictions must be in the year after fitting")
    recorded_years = [fold["fit_end_year"] for fold in summary["folds"]]
    if len(set(recorded_years)) != len(recorded_years) or set(recorded_years) != set(
        pred.fit_end_year.unique()
    ):
        raise ValueError("Prediction folds differ from the recorded folds")
    differences = []
    for fold in summary["folds"]:
        year = fold["fit_end_year"]
        frame = pred.loc[pred.fit_end_year.eq(year)]
        actual = {
            "forecast_year": year + 1,
            "forecast_rows": len(frame),
            "forecast_stations": frame.station.nunique(),
            "regression": {name: score(frame.target, frame[name]) for name in models},
            "classifier": event_metrics(frame.target.gt(120), frame.exceedance_probability),
            "event_comparison": compare_event_decisions(frame),
        }
        expected = {key: fold[key] for key in actual}
        differences.extend(compare_values(actual, expected, f"fold[{year}]"))
    actual = {
        "pooled_descriptive_regression": {name: score(pred.target, pred[name]) for name in models},
        "pooled_classifier": event_metrics(pred.target.gt(120), pred.exceedance_probability),
        "pooled_event_comparison": compare_event_decisions(pred),
    }
    differences.extend(compare_values(actual, {key: summary[key] for key in actual}))
    if differences:
        raise ValueError(
            "Exploratory predictions disagree with summary:\n" + "\n".join(differences)
        )


def verify(results: Path, reference: Path) -> dict:
    summary = json.loads((results / "earlier-year-summary.json").read_text())
    hashes = summary.get("provenance", {}).get("artifact_sha256", {})
    required = {"earlier-year-predictions.csv", "classifier-pr-curve.csv"}
    if set(hashes) != required:
        raise ValueError("Missing or unexpected exploratory artifact hashes; rerun backtest")
    for name, expected in hashes.items():
        if sha256_file(results / name) != expected:
            raise ValueError(f"Exploratory artifact checksum mismatch: {name}")
    pred = pd.read_csv(
        results / "earlier-year-predictions.csv", dtype={"station": str}, parse_dates=["date"]
    )
    check_predictions(pred, summary)
    precision, recall, thresholds = precision_recall_curve(
        pred.target.gt(120), pred.exceedance_probability
    )
    curve = pd.read_csv(results / "classifier-pr-curve.csv")
    actual_curve = curve[["precision", "recall", "threshold"]].to_numpy()
    expected_curve = np.column_stack([precision, recall, np.r_[thresholds, np.nan]])
    if actual_curve.shape != expected_curve.shape or not np.allclose(
        actual_curve, expected_curve, rtol=1e-10, atol=1e-12, equal_nan=True
    ):
        raise ValueError("Classifier curve disagrees with saved probabilities")
    for filename in ["earlier-year-summary.json", "diagnostics-summary.json"]:
        actual = json.loads((results / filename).read_text())
        expected = json.loads((reference / filename).read_text())
        actual.pop("provenance", None)
        expected.pop("provenance", None)
        differences = compare_values(actual, expected, filename)
        if differences:
            raise ValueError("Exploratory reference differs:\n" + "\n".join(differences))
    return {
        "status": "passed",
        "forecast_rows": len(pred),
        "folds": len(summary["folds"]),
        "relative_tolerance": 1e-10,
        "absolute_tolerance": 1e-12,
        "artifact_sha256": hashes,
        "reference_sha256": {
            name: sha256_file(reference / name)
            for name in ["earlier-year-summary.json", "diagnostics-summary.json"]
        },
        "scope": "Backtest hashes, all forecast metrics and PR curve recomputed from CSV; "
        "both scientific summaries compared with committed references. Diagnostics input "
        "integrity is established by the preceding primary verifier, not this function.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results/exploratory"))
    parser.add_argument("--reference", type=Path, default=Path("docs/receipts"))
    args = parser.parse_args()
    receipt = verify(args.results, args.reference)
    (args.results / "verification.json").write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
