"""Retrospective weather pilot on identical weather-complete comparison cohorts."""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from chloride.console import print_scores
from chloride.data import FEATURES
from chloride.download import sha256_file
from chloride.experiment import make_model, median_predict, score, validate_predictions
from chloride.provenance import code_provenance
from chloride.verify import compare_values
from chloride.weather_data import (
    WEATHER_FEATURES,
    add_weather_windows,
    decode_daily,
    pinned_inputs,
    select_pilot,
)

MODELS = ("seasonal_median", "boosting_history", "boosting_weather")
OUT = Path("results/weather")


def replay_inputs():
    """Reconstruct station selection and weather from hash-pinned source responses."""
    features, inventory, inventory_hash = pinned_inputs()
    receipt = json.loads(Path("docs/receipts/weather-acquisition.json").read_text())
    if inventory_hash != receipt["inventory_sha256"]:
        raise ValueError("Weather acquisition used a different station inventory")
    if sha256_file(Path("results/features_primary.parquet")) != receipt["feature_sha256"]:
        raise ValueError("Weather acquisition used different primary features")
    selection = select_pilot(features, inventory)
    differences = compare_values(selection, receipt["selection"])
    if differences:
        raise ValueError(f"Weather pilot selection changed: {differences}")
    needed = {row["climate_id"] for row in selection if row["within_25_km"]}
    sources = receipt["sources"]
    if (
        len({s["climate_id"] for s in sources}) != len(sources)
        or {s["climate_id"] for s in sources} != needed
    ):
        raise ValueError("Pinned sources do not exactly cover selected weather stations")
    frames = []
    for source in sources:
        identifier = source["climate_id"]
        if not identifier.isalnum() or source["file"] != f"{identifier}.json.gz":
            raise ValueError("Unexpected weather snapshot filename")
        content = gzip.decompress(
            (Path("docs/source-snapshots/weather") / source["file"]).read_bytes()
        )
        if hashlib.sha256(content).hexdigest() != source["sha256"]:
            raise ValueError(f"Weather source checksum mismatch: {identifier}")
        daily = decode_daily(content, identifier)
        if len(daily) != source["rows"]:
            raise ValueError("Weather source record count changed")
        frames.append(daily)
    daily = (
        pd.concat(frames, ignore_index=True)
        if frames
        else pd.DataFrame(columns=["climate_id", "date", "precipitation", "temperature"])
    )
    return add_weather_windows(features, selection, daily), receipt


def fold_cohorts(cohort, year):
    """Select sufficient fitting histories without using forecast completeness counts."""
    complete = cohort.loc[cohort.weather_complete]
    fitting = complete.loc[complete.year.lt(year)]
    counts = fitting.groupby("station").size()
    stations = counts[counts.ge(24)].index
    fitting = fitting.loc[fitting.station.isin(stations)]
    forecast = complete.loc[complete.year.eq(year) & complete.station.isin(stations)]
    return fitting, forecast


def summarize(predictions):
    validate_predictions(predictions, list(MODELS))
    return {
        "metrics": {name: score(predictions.target, predictions[name]) for name in MODELS},
        "weather_minus_history_mae": float(
            (predictions.boosting_weather - predictions.target).abs().mean()
            - (predictions.boosting_history - predictions.target).abs().mean()
        ),
    }


def run_fold(cohort, year, params):
    fitting, forecast = fold_cohorts(cohort, year)
    details = {
        "forecast_year": year,
        "fitting_rows": len(fitting),
        "fitting_stations": fitting.station.nunique(),
        "forecast_rows": len(forecast),
        "forecast_stations": forecast.station.nunique(),
        "eligible_stations": sorted(fitting.station.unique()),
        "fit_end_date": fitting.date.max().isoformat() if len(fitting) else None,
        "forecast_start_date": forecast.date.min().isoformat() if len(forecast) else None,
    }
    if len(fitting) < 100 or fitting.station.nunique() < 2 or forecast.station.nunique() < 2:
        return details | {"status": "insufficient under fixed coverage gates"}, None
    if fitting.date.max() >= forecast.date.min():
        raise ValueError("Weather fold must fit strictly before forecasting")
    prediction = forecast[["station", "date", "year", "season", "target", "climate_id"]].copy()
    prediction["seasonal_median"] = median_predict(fitting, forecast)
    for name, columns in [
        ("boosting_history", FEATURES),
        ("boosting_weather", FEATURES + WEATHER_FEATURES),
    ]:
        model = make_model("boosting", params)
        with threadpool_limits(limits=2):
            model.fit(fitting[columns], fitting.target)
            prediction[name] = np.maximum(0, model.predict(forecast[columns]))
    return details | {"status": "evaluated", **summarize(prediction)}, prediction


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cohort, acquisition = replay_inputs()
    cohort.to_csv(OUT / "cohort.csv", index=False)
    coverage = cohort.groupby(["station", "year", "season"], as_index=False).agg(
        available_primary_visits=("weather_complete", "size"),
        weather_complete_visits=("weather_complete", "sum"),
    )
    coverage.to_csv(OUT / "coverage.csv", index=False)
    config = json.loads(Path("docs/receipts/frozen-config.json").read_text())["configs"]["boosting"]
    folds, predictions = [], []
    for year in range(2016, 2021):
        result, prediction = run_fold(cohort, year, config)
        folds.append(result)
        if prediction is not None:
            predictions.append(prediction)
        if result["status"] == "evaluated":
            print_scores(
                f"Weather pilot {year}: {result['forecast_rows']:,} visits "
                f"at {result['forecast_stations']:,} stations; identical complete-case rows",
                result["metrics"],
            )
        else:
            print(f"Weather pilot {year}: {result['status']}", flush=True)
    pooled = pd.concat(predictions, ignore_index=True) if predictions else None
    if pooled is not None:
        pooled.to_csv(OUT / "predictions.csv", index=False)
    elif (OUT / "predictions.csv").exists():
        raise ValueError("Stale predictions exist for a pilot with no evaluable folds")
    receipt = {
        "status": "exploratory retrospective weather comparison",
        "selected_pwqmn_stations": len(acquisition["selection"]),
        "within_distance_stations": sum(r["within_25_km"] for r in acquisition["selection"]),
        "weather_stations": len(acquisition["sources"]),
        "available_primary_rows": len(cohort),
        "weather_complete_rows": int(cohort.weather_complete.sum()),
        "folds": folds,
        "pooled": {"visits": len(pooled), "stations": pooled.station.nunique(), **summarize(pooled)}
        if pooled is not None
        else None,
        "artifact_sha256": {
            name: sha256_file(OUT / name)
            for name in ["cohort.csv", "coverage.csv"]
            + (["predictions.csv"] if pooled is not None else [])
        },
        "provenance": {
            **code_provenance(),
            "acquisition_sha256": sha256_file(Path("docs/receipts/weather-acquisition.json")),
            "protocol_sha256": sha256_file(Path("docs/weather-extension-protocol.md")),
            "config_sha256": sha256_file(Path("docs/receipts/frozen-config.json")),
        },
        "limits": "Post-inspection pilot selected by early coverage. Later-selected fixed model settings, incomplete weather subset, proximity proxies and assumed weather availability preclude causal, operational or confirmatory claims. Original primary study unchanged.",
    }
    (OUT / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(
        f"Weather coverage: {receipt['weather_complete_rows']:,} complete rows out of "
        f"{receipt['available_primary_rows']:,} matched primary rows.",
        flush=True,
    )
    if receipt["pooled"] is not None:
        print_scores(
            "Pooled weather-pilot errors (restricted subset)", receipt["pooled"]["metrics"]
        )
        print(
            f"Weather minus history MAE: {receipt['pooled']['weather_minus_history_mae']:+.3f} mg/L "
            "(negative favors weather).",
            flush=True,
        )
    print(f"Full coverage, results and provenance: {OUT / 'summary.json'}", flush=True)


if __name__ == "__main__":
    main()
