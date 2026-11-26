"""Reconcile saved weather-pilot cohorts, coverage, forecasts and scientific results."""

import argparse
import json
from pathlib import Path

import pandas as pd

from chloride.download import sha256_file
from chloride.experiment import median_predict, validate_predictions
from chloride.verify import compare_values
from chloride.weather_experiment import MODELS, fold_cohorts, replay_inputs, summarize


def same_frame(actual, expected, label):
    try:
        pd.testing.assert_frame_equal(
            actual.reset_index(drop=True),
            expected.reset_index(drop=True),
            check_dtype=False,
            rtol=1e-10,
            atol=1e-12,
        )
    except AssertionError as error:
        raise ValueError(f"Weather {label} differs from reconstructed inputs: {error}") from error


def verify(output=Path("results/weather"), reference=Path("docs/receipts/weather-summary.json")):
    actual = json.loads((output / "summary.json").read_text())
    expected = json.loads(reference.read_text())
    cohort, acquisition = replay_inputs()
    for name, path in [
        ("acquisition", Path("docs/receipts/weather-acquisition.json")),
        ("protocol", Path("docs/weather-extension-protocol.md")),
        ("config", Path("docs/receipts/frozen-config.json")),
    ]:
        if actual["provenance"][name + "_sha256"] != sha256_file(path):
            raise ValueError(f"Weather {name} changed since evaluation")
    names = {"cohort.csv", "coverage.csv"} | (
        {"predictions.csv"} if actual["pooled"] is not None else set()
    )
    if set(actual["artifact_sha256"]) != names:
        raise ValueError("Weather artifact list differs from required outputs")
    for name in names:
        if sha256_file(output / name) != actual["artifact_sha256"][name]:
            raise ValueError(f"Weather artifact checksum mismatch: {name}")
    saved = pd.read_csv(
        output / "cohort.csv",
        dtype={"station": str, "climate_id": str},
        parse_dates=["date", "history_date"],
    )
    same_frame(saved, cohort, "cohort")
    coverage = cohort.groupby(["station", "year", "season"], as_index=False).agg(
        available_primary_visits=("weather_complete", "size"),
        weather_complete_visits=("weather_complete", "sum"),
    )
    same_frame(pd.read_csv(output / "coverage.csv", dtype={"station": str}), coverage, "coverage")
    pred = None
    if actual["pooled"] is not None:
        pred = pd.read_csv(
            output / "predictions.csv",
            dtype={"station": str, "climate_id": str},
            parse_dates=["date"],
        )
        validate_predictions(pred, list(MODELS))
        if (
            pred.date.isna().any()
            or not pred.year.eq(pred.date.dt.year).all()
            or not pred.year.between(2016, 2020).all()
        ):
            raise ValueError("Weather forecast dates/years must lie in 2016-2020 and agree")
    elif (output / "predictions.csv").exists():
        raise ValueError("Unexpected predictions for an insufficient pilot")
    if [row["forecast_year"] for row in actual["folds"]] != list(range(2016, 2021)):
        raise ValueError("Weather summary must contain all five fixed folds")
    differences = []
    predicted_rows = 0
    for fold in actual["folds"]:
        year = fold["forecast_year"]
        fitting, forecast = fold_cohorts(cohort, year)
        enough = (
            len(fitting) >= 100
            and fitting.station.nunique() >= 2
            and forecast.station.nunique() >= 2
        )
        computed = {
            "forecast_year": year,
            "fitting_rows": len(fitting),
            "fitting_stations": fitting.station.nunique(),
            "forecast_rows": len(forecast),
            "forecast_stations": forecast.station.nunique(),
            "eligible_stations": sorted(fitting.station.unique()),
            "fit_end_date": fitting.date.max().isoformat() if len(fitting) else None,
            "forecast_start_date": forecast.date.min().isoformat() if len(forecast) else None,
            "status": "evaluated" if enough else "insufficient under fixed coverage gates",
        }
        part = pred.loc[pred.year.eq(year)] if pred is not None else pd.DataFrame()
        if enough:
            if part.empty:
                raise ValueError(f"Missing weather forecasts for eligible fold {year}")
            keys = ["station", "date", "year", "season", "target", "climate_id"]
            same_frame(part[keys], forecast[keys], f"forecast cohort {year}")
            same_frame(
                part[["seasonal_median"]],
                pd.DataFrame({"seasonal_median": median_predict(fitting, forecast)}),
                f"baseline {year}",
            )
            computed.update(summarize(part))
            predicted_rows += len(part)
        elif not part.empty:
            raise ValueError(f"Forecasts exist for insufficient weather fold {year}")
        differences.extend(compare_values(computed, fold, f"fold[{year}]"))
    if pred is not None:
        if len(pred) != predicted_rows:
            raise ValueError("Weather forecasts contain unaccounted rows")
        differences.extend(
            compare_values(
                {"visits": len(pred), "stations": pred.station.nunique(), **summarize(pred)},
                actual["pooled"],
                "pooled",
            )
        )
    counts = {
        "selected_pwqmn_stations": len(acquisition["selection"]),
        "within_distance_stations": sum(row["within_25_km"] for row in acquisition["selection"]),
        "weather_stations": len(acquisition["sources"]),
        "available_primary_rows": len(cohort),
        "weather_complete_rows": int(cohort.weather_complete.sum()),
    }
    differences.extend(
        compare_values(counts, {key: actual[key] for key in counts}, "coverage_counts")
    )
    for result in (actual, expected):
        result.pop("provenance", None)
        result.pop("artifact_sha256", None)
    differences.extend(compare_values(actual, expected, "frozen_reference"))
    if differences:
        raise ValueError("Weather verification failed:\n" + "\n".join(differences))
    return {
        "status": "passed",
        "forecast_rows": predicted_rows,
        "cohort_rows": len(cohort),
        "folds": 5,
        "relative_tolerance": 1e-10,
        "absolute_tolerance": 1e-12,
        "reference_sha256": sha256_file(reference),
        "scope": "Pinned sources and regenerated station selection/windows; saved cohort and coverage; exact fold forecast identities and baseline; recomputed fold/pooled metrics; frozen scientific reference. Does not independently refit boosting or establish historical weather publication timing.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results/weather"))
    parser.add_argument(
        "--reference", type=Path, default=Path("docs/receipts/weather-summary.json")
    )
    args = parser.parse_args()
    receipt = verify(args.results, args.reference)
    (args.results / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
