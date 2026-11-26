"""Verify earlier-only selection receipts and serialized outer-year forecasts."""

import argparse
import json
import math
from pathlib import Path

import pandas as pd

from chloride.download import sha256_file
from chloride.experiment import score, validate_predictions
from chloride.historical_selection import MODELS, compare_same_cohort
from chloride.verify import compare_values


def verify_selections(summary):
    """Check fold chronology, complete candidate grids, and deterministic MAE winners."""
    for fold in summary["folds"]:
        year = fold["forecast_year"]
        if not (
            fold["inner_fit_end_year"] == year - 2
            and fold["inner_validation_year"] == year - 1
            and fold["outer_fit_end_year"] == year - 1
        ):
            raise ValueError(f"Invalid selection chronology for {year}")
        for name in ("ridge", "boosting"):
            trials = [trial for trial in fold["inner_trials"] if trial["model"] == name]
            if [trial["params"] for trial in trials] != summary["candidate_grids"][name]:
                raise ValueError(f"Incomplete or reordered candidate grid for {year}/{name}")
            if not trials or any(
                not math.isfinite(trial[metric]) or trial[metric] < 0
                for trial in trials
                for metric in ["mae", "rmse"]
            ):
                raise ValueError(f"Invalid validation metrics for {year}/{name}")
            winner = min(trials, key=lambda trial: trial["mae"])["params"]
            if winner != fold["selected_configs"][name]:
                raise ValueError(
                    f"Recorded winner is not the validation MAE minimum for {year}/{name}"
                )


def verify(output: Path, fixed_path: Path, reference: Path):
    actual = json.loads((output / "summary.json").read_text())
    expected = json.loads(reference.read_text())
    provenance = actual["provenance"]
    prediction_path = output / "predictions.csv"
    for path, key in [
        (prediction_path, "prediction_sha256"),
        (fixed_path, "fixed_prediction_sha256"),
    ]:
        if sha256_file(path) != provenance[key]:
            raise ValueError(f"Historical-selection input/output checksum mismatch: {path.name}")
    verify_selections(actual)
    pred = pd.read_csv(prediction_path, dtype={"station": str}, parse_dates=["date"])
    fixed = pd.read_csv(fixed_path, dtype={"station": str}, parse_dates=["date"])
    validate_predictions(pred, list(MODELS))
    if pred.date.isna().any() or not pred.date.dt.year.eq(pred.fit_end_year + 1).all():
        raise ValueError("Forecast rows do not follow their fitting-year cutoff")
    years = [fold["forecast_year"] for fold in actual["folds"]]
    if len(years) != len(set(years)) or set(years) != set(pred.date.dt.year.unique()):
        raise ValueError("Serialized forecast years differ from recorded folds")
    differences = []
    for fold in actual["folds"]:
        year = fold["forecast_year"]
        frame = pred.loc[pred.date.dt.year.eq(year)]
        fixed_frame = fixed.loc[fixed.date.dt.year.eq(year)]
        computed = {
            "forecast_rows": len(frame),
            "forecast_stations": frame.station.nunique(),
            "regression": {name: score(frame.target, frame[name]) for name in MODELS},
            "comparison": compare_same_cohort(frame, fixed_frame),
        }
        differences.extend(
            compare_values(computed, {key: fold[key] for key in computed}, f"fold[{year}]")
        )
    computed = {"forecast_rows": len(pred), "pooled_comparison": compare_same_cohort(pred, fixed)}
    differences.extend(compare_values(computed, {key: actual[key] for key in computed}))
    actual.pop("provenance")
    expected.pop("provenance", None)
    differences.extend(compare_values(actual, expected, "frozen_reference"))
    if differences:
        raise ValueError("Historical selection differs:\n" + "\n".join(differences))
    return {
        "status": "passed",
        "forecast_rows": len(pred),
        "folds": len(years),
        "inner_candidate_fits": sum(len(fold["inner_trials"]) for fold in actual["folds"]),
        "relative_tolerance": 1e-10,
        "absolute_tolerance": 1e-12,
        "reference_sha256": sha256_file(reference),
        "prediction_sha256": provenance["prediction_sha256"],
        "scope": "Fixed-comparison input and prediction hashes, recorded selection chronology and MAE winners, complete candidate grids, all outer cohort/metric comparisons and frozen scientific reference. Does not independently refit inner candidates or make the study confirmatory.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results/historical-selection"))
    parser.add_argument(
        "--fixed-predictions",
        type=Path,
        default=Path("results/exploratory/earlier-year-predictions.csv"),
    )
    parser.add_argument(
        "--reference", type=Path, default=Path("docs/receipts/historical-selection-summary.json")
    )
    args = parser.parse_args()
    receipt = verify(args.results, args.fixed_predictions, args.reference)
    (args.results / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
