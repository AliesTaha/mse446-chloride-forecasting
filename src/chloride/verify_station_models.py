"""Reconcile local-model cohorts and metrics without refitting estimators."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from chloride.download import sha256_file
from chloride.experiment import median_predict, validate_predictions
from chloride.station_models import (
    ALPHA,
    FEATURES,
    MINIMUM_FITTING_ROWS,
    MODELS,
    OUT,
    cohorts,
    load_visits,
    station_year_comparison,
    summarize,
)
from chloride.verify import compare_values


def verify_predictions(actual, predictions, visits):
    """Rebuild declared cohorts, features and baselines, then recalculate all metrics."""
    if (
        actual["features"] != FEATURES
        or actual["alpha"] != ALPHA
        or actual["minimum_fitting_rows"] != MINIMUM_FITTING_ROWS
    ):
        raise ValueError("Station-model settings differ from the protocol")
    if [fold["forecast_year"] for fold in actual["folds"]] != list(range(2016, 2021)):
        raise ValueError("Expected exactly the five chronological forecast folds")
    validate_predictions(predictions, list(MODELS))
    dates = pd.to_datetime(predictions.date, errors="coerce")
    if (
        dates.isna().any()
        or not dates.dt.year.between(2016, 2020).all()
        or not dates.dt.year.eq(predictions.year).all()
        or not predictions.fit_end_year.eq(predictions.year - 1).all()
    ):
        raise ValueError("Forecast dates, years and fitting cutoffs are inconsistent")
    differences = []
    for fold in actual["folds"]:
        year = fold["forecast_year"]
        fitting, expected, details = cohorts(visits, year)
        frame = predictions.loc[predictions.year.eq(year)].set_index(["station", "date"])
        wanted = expected.set_index(["station", "date"])
        frame, wanted = frame.sort_index(), wanted.sort_index()
        if not frame.index.equals(wanted.index):
            raise ValueError(f"Forecast cohort keys differ for {year}")
        columns = ["target", *FEATURES]
        if not np.allclose(frame[columns], wanted[columns], rtol=1e-10, atol=1e-12):
            raise ValueError(f"Forecast targets or features differ for {year}")
        if not np.array_equal(frame.season, wanted.season):
            raise ValueError(f"Forecast seasons differ for {year}")
        frame = frame.reset_index()
        counts = fitting.groupby("station").size()
        if not np.array_equal(frame.station_training_rows, frame.station.map(counts)):
            raise ValueError(f"Station fitting counts differ for {year}")
        for name, expected_values in [
            ("persistence", frame.lag1),
            ("seasonal_median", median_predict(fitting, frame)),
        ]:
            if not np.allclose(frame[name], expected_values, rtol=1e-10, atol=1e-12):
                raise ValueError(f"Reconstructed {name} differs for {year}")
        computed = details | summarize(frame)
        differences.extend(compare_values(fold, computed, f"fold[{year}]"))
    computed = {
        "pooled_descriptive": summarize(predictions),
        "station_year_comparison": station_year_comparison(predictions),
    }
    differences.extend(compare_values(actual, computed))
    if differences:
        raise ValueError("Station-model evidence differs:\n" + "\n".join(differences))


def verify(output=OUT, reference=Path("docs/receipts/station-model-summary.json")):
    actual = json.loads((output / "summary.json").read_text())
    expected = json.loads(reference.read_text())
    provenance = actual["provenance"]
    for path, key in [
        (output / "predictions.csv", "prediction_sha256"),
        (Path("docs/receipts/source-manifest.json"), "source_manifest_sha256"),
        (Path("docs/station-model-protocol.md"), "protocol_sha256"),
    ]:
        if sha256_file(path) != provenance[key]:
            raise ValueError(f"Station-model input/output checksum mismatch: {path.name}")
    predictions = pd.read_csv(
        output / "predictions.csv", dtype={"station": str}, parse_dates=["date"]
    )
    verify_predictions(actual, predictions, load_visits())
    differences = compare_values(
        {key: value for key, value in actual.items() if key != "provenance"},
        {key: value for key, value in expected.items() if key != "provenance"},
        "frozen_reference",
    )
    if differences:
        raise ValueError("Station-model reference differs:\n" + "\n".join(differences))
    return {
        "status": "passed",
        "forecast_rows": len(predictions),
        "folds": len(actual["folds"]),
        "prediction_sha256": provenance["prediction_sha256"],
        "reference_sha256": sha256_file(reference),
        "relative_tolerance": 1e-10,
        "absolute_tolerance": 1e-12,
        "scope": "Pinned source hashes; reconstructed common cohort keys, targets, features, fitting counts and baselines; raw-to-clipped predictions; all metrics and frozen reference. Reuses the feature builder and does not independently refit Ridge models or establish causal effects.",
    }


if __name__ == "__main__":
    result = verify()
    (OUT / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
