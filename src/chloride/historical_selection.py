"""Exploratory chronological selection audit, specified before this extension ran.

Each forecast year selects settings on the preceding year, using still earlier
fitting data. Previously inspected outcomes make this retrospective, not a new
untouched confirmation. The original primary experiment remains unchanged.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from chloride.backtest import FOLD_END_YEARS, temporal_fold
from chloride.console import print_scores
from chloride.data import FEATURES, clean_records, read_records
from chloride.download import sha256_file
from chloride.experiment import make_model, predictions, score
from chloride.provenance import code_provenance
from chloride.verify_exploratory import verify as verify_exploratory

MODELS = ("persistence", "seasonal_median", "ridge", "boosting")


def select_past_configs(train, validation, grids):
    """Select by one earlier validation year; stable grid order breaks ties."""
    if train.empty or validation.empty or train.date.max() >= validation.date.min():
        raise ValueError("Inner fitting must precede a nonempty validation cohort")
    trials, selected = [], {}
    for name in ("ridge", "boosting"):
        if not grids.get(name):
            raise ValueError(f"No candidate configurations for {name}")
        model_trials = []
        for params in grids[name]:
            estimator = make_model(name, params)
            with threadpool_limits(limits=2):
                estimator.fit(train[FEATURES], train.target)
                forecast = np.maximum(0, estimator.predict(validation[FEATURES]))
            trial = {"model": name, "params": params, **score(validation.target, forecast)}
            model_trials.append(trial)
        selected[name] = min(model_trials, key=lambda trial: trial["mae"])["params"]
        trials.extend(model_trials)
    return selected, trials


def run_fold(visits, forecast_year, grids):
    inner_train, validation, inner_stations = temporal_fold(visits, forecast_year - 2)
    selected, trials = select_past_configs(inner_train, validation, grids)
    outer_train, test, outer_stations = temporal_fold(visits, forecast_year - 1)
    if validation.date.max() >= test.date.min():
        raise ValueError("Selection data must precede every outer forecast")
    forecast = predictions(outer_train, test, selected)
    forecast["fit_end_year"] = forecast_year - 1
    return forecast, {
        "forecast_year": forecast_year,
        "inner_fit_end_year": forecast_year - 2,
        "inner_validation_year": forecast_year - 1,
        "inner_training_rows": len(inner_train),
        "inner_validation_rows": len(validation),
        "inner_eligible_stations": len(inner_stations),
        "outer_fit_end_year": forecast_year - 1,
        "outer_training_rows": len(outer_train),
        "outer_eligible_stations": len(outer_stations),
        "forecast_rows": len(test),
        "forecast_stations": test.station.nunique(),
        "selected_configs": selected,
        "inner_trials": trials,
        "regression": {name: score(forecast.target, forecast[name]) for name in MODELS},
    }


def compare_same_cohort(forecast, fixed):
    """Refuse cohort changes; compare each selection strategy on the same targets."""
    paired = forecast.merge(
        fixed,
        on=["station", "date"],
        how="outer",
        suffixes=("", "_fixed"),
        validate="one_to_one",
        indicator=True,
    )
    if not paired["_merge"].eq("both").all():
        raise ValueError("Historical-selection and fixed-setting cohorts differ")
    if not np.allclose(paired.target, paired.target_fixed, rtol=0, atol=1e-12):
        raise ValueError("Historical-selection targets differ from the fixed-setting targets")
    comparison = {}
    for name in MODELS:
        new = score(paired.target, paired[name])
        old = score(paired.target, paired[f"{name}_fixed"])
        comparison[name] = {
            "historical_selection": new,
            "later_selected_fixed_settings": old,
            "mae_change_historical_minus_fixed": new["mae"] - old["mae"],
            "rmse_change_historical_minus_fixed": new["rmse"] - old["rmse"],
        }
    return comparison


def run():
    reference = Path("docs/receipts")
    earlier = Path("results/exploratory")
    verify_exploratory(earlier, reference)
    manifest = json.loads((reference / "source-manifest.json").read_text())
    for resource in manifest["resources"]:
        if sha256_file(Path("data/raw") / resource["filename"]) != resource["sha256"]:
            raise ValueError(f"Raw source differs from the frozen snapshot: {resource['filename']}")
    coords = pd.read_csv("data/raw/PWQMN-Stations.csv", dtype=str, encoding="utf-8-sig")
    visits, _ = clean_records(read_records(), coords)
    frozen = json.loads((reference / "frozen-config.json").read_text())
    # Preserve the original candidate grid and tie order, not the later-selected winner.
    grids = {
        name: [trial["params"] for trial in frozen["trials"] if trial["model"] == name]
        for name in ("ridge", "boosting")
    }
    fixed = pd.read_csv(
        earlier / "earlier-year-predictions.csv", dtype={"station": str}, parse_dates=["date"]
    )
    forecasts, folds = [], []
    for fit_end_year in FOLD_END_YEARS:
        forecast, fold = run_fold(visits, fit_end_year + 1, grids)
        fold["comparison"] = compare_same_cohort(
            forecast, fixed.loc[fixed.fit_end_year.eq(fit_end_year)]
        )
        forecasts.append(forecast)
        folds.append(fold)
        print_scores(
            f"Earlier-only selection, {fold['forecast_year']}: "
            f"{fold['forecast_rows']:,} visits at {fold['forecast_stations']:,} stations",
            fold["regression"],
        )
        print(
            f"Selected settings: {json.dumps(fold['selected_configs'], sort_keys=True)}", flush=True
        )
    combined = pd.concat(forecasts, ignore_index=True)
    output = Path("results/historical-selection")
    output.mkdir(parents=True, exist_ok=True)
    predictions_path = output / "predictions.csv"
    combined.to_csv(predictions_path, index=False)
    # Recompute pooled values from serialized predictions, as a reviewer would.
    serialized = pd.read_csv(predictions_path, dtype={"station": str}, parse_dates=["date"])
    receipt = {
        "status": "exploratory retrospective earlier-only parameter selection",
        "protocol": "docs/historical-selection-protocol.md",
        "forecast_rows": len(serialized),
        "folds": folds,
        "candidate_grids": grids,
        "pooled_comparison": compare_same_cohort(serialized, fixed),
        "provenance": {
            **code_provenance(),
            "prediction_sha256": sha256_file(predictions_path),
            "fixed_prediction_sha256": sha256_file(earlier / "earlier-year-predictions.csv"),
            "protocol_sha256": sha256_file(Path("docs/historical-selection-protocol.md")),
            "source_manifest_sha256": sha256_file(reference / "source-manifest.json"),
            "frozen_grid_source_sha256": sha256_file(reference / "frozen-config.json"),
            "source_sha256": {
                filename: sha256_file(Path(__file__).parent / filename)
                for filename in [
                    "historical_selection.py",
                    "backtest.py",
                    "data.py",
                    "experiment.py",
                ]
            },
        },
        "caveat": "Selection labels precede each forecast year, but data design and all outcomes have already been inspected. This is not untouched confirmation or a replacement for the original test.",
    }
    (output / "summary.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print_scores(
        "Pooled earlier-only selection errors (retrospective)",
        {
            name: values["historical_selection"]
            for name, values in receipt["pooled_comparison"].items()
        },
    )
    print(f"Full comparison, trials and provenance: {output / 'summary.json'}", flush=True)


if __name__ == "__main__":
    run()
