"""Exploratory pooled versus station-specific Ridge on identical earlier-year visits."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from chloride.backtest import FOLD_END_YEARS, temporal_fold
from chloride.console import print_scores
from chloride.data import clean_records, read_records
from chloride.download import sha256_file
from chloride.experiment import make_model, median_predict, score, validate_predictions
from chloride.provenance import code_provenance

FEATURES = ["lag1", "lag2", "lag3", "lag_mean", "lag_std", "days_since", "month_sin", "month_cos"]
MODELS = ("persistence", "seasonal_median", "ridge_pooled", "ridge_station")
ALPHA = 0.1
MINIMUM_FITTING_ROWS = 24
TIE_TOLERANCE = 1e-10
OUT = Path("results/station-models")


def cohorts(visits, forecast_year):
    """Apply the extra local-model fitting gate equally to every comparator."""
    train, test, _ = temporal_fold(visits, forecast_year - 1)
    counts = train.groupby("station").size()
    eligible = counts[counts.ge(MINIMUM_FITTING_ROWS)].index
    fitting = train.loc[train.station.isin(eligible)].copy()
    forecast = test.loc[test.station.isin(eligible)].copy()
    if fitting.empty or forecast.empty:
        raise ValueError("No common cohort after the station-model fitting gate")
    details = {
        "forecast_year": forecast_year,
        "fit_end_year": forecast_year - 1,
        "fitting_rows_before_gate": len(train),
        "forecast_rows_before_gate": len(test),
        "fitting_rows": len(fitting),
        "forecast_rows": len(forecast),
        "fitting_stations": fitting.station.nunique(),
        "forecast_stations": forecast.station.nunique(),
        "fitting_counts": {str(k): int(v) for k, v in counts.items()},
        "eligible_stations": list(eligible),
    }
    return fitting, forecast, details


def fit_predict(fitting, forecast):
    """Fit preprocessing locally or globally; every saved row gets all methods."""
    if fitting.empty or forecast.empty or fitting.date.max() >= forecast.date.min():
        raise ValueError("Fitting dates must precede a nonempty forecast cohort")
    if not set(forecast.station).issubset(set(fitting.station)):
        raise ValueError("Every forecast station needs fitting history")
    output = forecast[["station", "date", "year", "season", "target", *FEATURES]].copy()
    output["persistence"] = forecast.lag1.to_numpy()
    output["seasonal_median"] = median_predict(fitting, forecast)
    output["station_training_rows"] = forecast.station.map(fitting.groupby("station").size())
    # Every estimator includes its own fitting-only imputer and standard scaler.
    with threadpool_limits(limits=2):
        pooled = make_model("ridge", {"alpha": ALPHA})
        pooled.fit(fitting[FEATURES], fitting.target)
        output["ridge_pooled_raw"] = pooled.predict(forecast[FEATURES])
        output["ridge_station_raw"] = np.nan
        for station, rows in forecast.groupby("station", sort=True):
            history = fitting.loc[fitting.station.eq(station)]
            local = make_model("ridge", {"alpha": ALPHA})
            local.fit(history[FEATURES], history.target)
            output.loc[rows.index, "ridge_station_raw"] = local.predict(rows[FEATURES])
    for name in ("ridge_pooled", "ridge_station"):
        output[name] = np.maximum(0, output[f"{name}_raw"])
    validate_predictions(output, list(MODELS))
    return output


def summarize(predictions):
    """Recompute errors and clipping counts from saved paired predictions."""
    validate_predictions(predictions, list(MODELS))
    metrics = {}
    for name in MODELS:
        error = (predictions[name] - predictions.target).abs()
        metrics[name] = {
            **score(predictions.target, predictions[name]),
            "macro_station_mae": float(error.groupby(predictions.station).mean().mean()),
        }
    for name in ("ridge_pooled", "ridge_station"):
        raw = predictions[f"{name}_raw"].to_numpy()
        if not np.isfinite(raw).all() or not np.array_equal(
            np.maximum(0, raw), predictions[name].to_numpy()
        ):
            raise ValueError("Saved Ridge outputs must apply finite raw values and zero clipping")
    return {
        "rows": len(predictions),
        "stations": predictions.station.nunique(),
        "metrics": metrics,
        "negative_predictions_clipped": {
            name: int(predictions[f"{name}_raw"].lt(0).sum())
            for name in ("ridge_pooled", "ridge_station")
        },
    }


def station_year_comparison(predictions):
    """Count paired MAE differences; overlapping years are not independent trials."""
    delta = (predictions.ridge_station - predictions.target).abs() - (
        predictions.ridge_pooled - predictions.target
    ).abs()
    groups = delta.groupby([predictions.station, predictions.year]).mean()
    return {
        "groups": len(groups),
        "local_lower_mae": int(groups.lt(-TIE_TOLERANCE).sum()),
        "tied_within_tolerance": int(groups.abs().le(TIE_TOLERANCE).sum()),
        "local_higher_mae": int(groups.gt(TIE_TOLERANCE).sum()),
        "tie_tolerance_mg_l": TIE_TOLERANCE,
    }


def load_visits():
    """Require the original raw snapshot before rebuilding fitting histories."""
    manifest_path = Path("docs/receipts/source-manifest.json")
    manifest = json.loads(manifest_path.read_text())
    for resource in manifest["resources"]:
        path = Path("data/raw") / resource["filename"]
        if sha256_file(path) != resource["sha256"]:
            raise ValueError(f"Source snapshot changed: {resource['filename']}")
    coordinates = pd.read_csv("data/raw/PWQMN-Stations.csv", dtype=str, encoding="utf-8-sig")
    visits, _ = clean_records(read_records(), coordinates)
    return visits


def main():
    frozen = json.loads(Path("docs/receipts/frozen-config.json").read_text())
    if frozen["configs"]["ridge"]["alpha"] != ALPHA:
        raise ValueError("Original selected alpha differs from the extension protocol")
    visits = load_visits()
    forecasts, folds = [], []
    for end_year in FOLD_END_YEARS:
        fitting, forecast, details = cohorts(visits, end_year + 1)
        prediction = fit_predict(fitting, forecast)
        prediction["fit_end_year"] = end_year
        forecasts.append(prediction)
        folds.append(details | summarize(prediction))
        print_scores(
            f"Station-model comparison {end_year + 1}: {len(prediction):,} common visits",
            folds[-1]["metrics"],
        )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "predictions.csv"
    pd.concat(forecasts, ignore_index=True).to_csv(path, index=False)
    saved = pd.read_csv(path, dtype={"station": str}, parse_dates=["date"])
    summary = {
        "status": "exploratory retrospective station-specific versus pooled Ridge",
        "features": FEATURES,
        "alpha": ALPHA,
        "minimum_fitting_rows": MINIMUM_FITTING_ROWS,
        "folds": folds,
        "pooled_descriptive": summarize(saved),
        "station_year_comparison": station_year_comparison(saved),
        "provenance": {
            **code_provenance(),
            "prediction_sha256": sha256_file(path),
            "source_manifest_sha256": sha256_file(Path("docs/receipts/source-manifest.json")),
            "protocol_sha256": sha256_file(Path("docs/station-model-protocol.md")),
            "source_sha256": {
                name: sha256_file(Path(__file__).parent / name)
                for name in ("station_models.py", "backtest.py", "data.py", "experiment.py")
            },
        },
        "limits": "Later-selected alpha, different local/global scaling and effective penalty per observation; overlapping stations across years; no causal pooling or transport-physics claim.",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print_scores(
        "Pooled station-model errors (descriptive)", summary["pooled_descriptive"]["metrics"]
    )
    print(f"Full results and provenance: {OUT / 'summary.json'}", flush=True)


if __name__ == "__main__":
    main()
