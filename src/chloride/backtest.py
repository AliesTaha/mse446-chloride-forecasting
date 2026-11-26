"""Exploratory earlier-year stability checks; not a new untouched test evaluation.

The fixed configuration was originally selected on 2021–2022. These backtests
therefore describe stability and ablation effects, not historical selection skill.
"""

import json
from numbers import Real
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

from chloride.console import print_scores
from chloride.data import FEATURES, build_features, clean_records, eligible_stations, read_records
from chloride.download import sha256_file
from chloride.experiment import SEED, median_predict, predictions, score
from chloride.provenance import code_provenance

HISTORY = ["lag1", "lag2", "lag3", "lag_mean", "lag_std", "days_since"]
ABLATIONS = {
    "history_only": HISTORY,
    "history_month": HISTORY + ["month_sin", "month_cos"],
    "history_location": HISTORY + ["latitude", "longitude"],
}
FOLD_END_YEARS = (2015, 2016, 2017, 2018, 2019)


def temporal_fold(visits: pd.DataFrame, fit_end_year: int, minimum: int = 24):
    """Derive eligibility before looking at the forecast year or later coverage."""
    history = visits.loc[visits.year.le(fit_end_year)]
    stations = eligible_stations(history, minimum=minimum)
    available = visits.loc[visits.year.le(fit_end_year + 1)]
    features = build_features(available, stations)
    train = features.loc[features.year.le(fit_end_year)].copy()
    test = features.loc[features.year.eq(fit_end_year + 1)].copy()
    if train.empty or test.empty:
        raise ValueError(f"Fold ending {fit_end_year} has no training or forecast rows")
    return train, test, stations


def regressor(params: dict, loss: str = "squared_error"):
    return make_pipeline(
        SimpleImputer(strategy="median"),
        HistGradientBoostingRegressor(
            **params,
            loss=loss,
            max_iter=200,
            learning_rate=0.08,
            early_stopping=False,
            random_state=SEED,
        ),
    )


def event_metrics(truth, probability, threshold=0.5):
    # Validate before boolean conversion: bool(NaN) is True, which would turn
    # missing outcomes into observed exceedances without an error.
    truth = np.asarray(truth)
    probability = np.asarray(probability, dtype=float)
    if truth.ndim != 1 or truth.size == 0 or truth.shape != probability.shape:
        raise ValueError("Event labels and probabilities must be matching nonempty vectors")
    if not np.isin(truth, [False, True]).all():
        raise ValueError("Event labels must be observed binary values (0/1 or False/True)")
    if (
        isinstance(threshold, (bool, np.bool_))
        or not isinstance(threshold, Real)
        or not np.isfinite(threshold)
        or not 0 <= threshold <= 1
    ):
        raise ValueError("Decision threshold must be a finite number in [0, 1]")
    truth = truth.astype(bool)
    if not np.isfinite(probability).all() or ((probability < 0) | (probability > 1)).any():
        raise ValueError("Probabilities must lie in [0, 1]")
    alarm = probability >= threshold
    tp = int((truth & alarm).sum())
    fp = int((~truth & alarm).sum())
    fn = int((truth & ~alarm).sum())
    return {
        "threshold": threshold,
        "events": int(truth.sum()),
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "average_precision": float(average_precision_score(truth, probability))
        if truth.any()
        else None,
        "brier_score": float(np.mean((probability - truth.astype(float)) ** 2)),
    }


def compare_event_decisions(forecast: pd.DataFrame) -> dict:
    """Compare fixed decisions on identical visits; regression values are not probabilities."""
    truth = forecast.target.gt(120)
    methods = {
        name: forecast[name].gt(120)
        for name in ["persistence", "seasonal_median", "ridge", "boosting", "boosting_absolute"]
    }
    methods["classifier"] = forecast.exceedance_probability.ge(0.5)
    comparison = {}
    for name, alarms in methods.items():
        tp = int((truth & alarms).sum())
        fp = int((~truth & alarms).sum())
        fn = int((truth & ~alarms).sum())
        comparison[name] = {
            "visits": len(forecast),
            "events": int(truth.sum()),
            "decision_rule": "probability >= 0.5"
            if name == "classifier"
            else "concentration > 120 mg/L",
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
        }
    return comparison


def run_fold(visits, fit_end_year, configs):
    train, test, stations = temporal_fold(visits, fit_end_year)
    forecast = predictions(train, test, configs)
    params = configs["boosting"]
    with threadpool_limits(limits=2):
        model = regressor(params, loss="absolute_error")
        model.fit(train[FEATURES], train.target)
        forecast["boosting_absolute"] = np.maximum(0, model.predict(test[FEATURES]))
        for name, columns in ABLATIONS.items():
            model = regressor(params)
            model.fit(train[columns], train.target)
            forecast[name] = np.maximum(0, model.predict(test[columns]))
        labels = train.target.gt(120)
        if labels.nunique() == 1:
            probability = np.full(len(test), float(labels.iloc[0]))
        else:
            classifier = make_pipeline(
                SimpleImputer(strategy="median"),
                HistGradientBoostingClassifier(
                    **params,
                    max_iter=200,
                    learning_rate=0.08,
                    early_stopping=False,
                    random_state=SEED,
                ),
            )
            classifier.fit(train[FEATURES], labels)
            probability = classifier.predict_proba(test[FEATURES])[:, 1]
    # Separate baseline sensitivity: permit all historical visits, including initial no-lag rows.
    all_history = visits.loc[visits.year.le(fit_end_year) & visits.station.isin(stations)].copy()
    all_history["season"] = ((all_history.date.dt.month % 12) // 3).map(
        {0: "DJF", 1: "MAM", 2: "JJA", 3: "SON"}
    )
    forecast["median_all_history"] = median_predict(all_history, test)
    models = [
        "persistence",
        "seasonal_median",
        "ridge",
        "boosting",
        "boosting_absolute",
        *ABLATIONS,
        "median_all_history",
    ]
    metrics = {name: score(test.target, forecast[name]) for name in models}
    forecast["exceedance_probability"] = probability
    forecast["fit_end_year"] = fit_end_year
    metadata = {
        "fit_end_year": fit_end_year,
        "forecast_year": fit_end_year + 1,
        "training_rows": len(train),
        "forecast_rows": len(test),
        "eligible_stations": len(stations),
        "forecast_stations": test.station.nunique(),
        "regression": metrics,
        "event_comparison": compare_event_decisions(forecast),
        "classifier": event_metrics(test.target.gt(120), probability),
    }
    return forecast, metadata


def run():
    output = Path("results/exploratory")
    output.mkdir(parents=True, exist_ok=True)
    coords = pd.read_csv("data/raw/PWQMN-Stations.csv", dtype=str, encoding="utf-8-sig")
    visits, _ = clean_records(read_records(), coords)
    configs = json.loads(Path("docs/receipts/frozen-config.json").read_text())["configs"]
    forecasts = []
    folds = []
    for year in FOLD_END_YEARS:
        forecast, metadata = run_fold(visits, year, configs)
        forecasts.append(forecast)
        folds.append(metadata)
        print_scores(
            f"Exploratory {metadata['forecast_year']}: {metadata['forecast_rows']:,} visits "
            f"at {metadata['forecast_stations']:,} stations; later-selected fixed settings",
            metadata["regression"],
        )
        classifier = metadata["event_comparison"]["classifier"]
        print(
            f"Classifier: {classifier['true_positive']} detections, "
            f"{classifier['false_positive']} false alarms, "
            f"{classifier['false_negative']} missed exceedances.",
            flush=True,
        )
    combined = pd.concat(forecasts, ignore_index=True)
    if combined.duplicated(["station", "date"]).any():
        raise ValueError("Overlapping forecast visits across folds")
    combined.to_csv(output / "earlier-year-predictions.csv", index=False)
    pooled = {name: score(combined.target, combined[name]) for name in folds[0]["regression"]}
    events = event_metrics(combined.target.gt(120), combined.exceedance_probability)
    precision, recall, threshold = precision_recall_curve(
        combined.target.gt(120), combined.exceedance_probability
    )
    pd.DataFrame(
        {"precision": precision, "recall": recall, "threshold": np.r_[threshold, np.nan]}
    ).to_csv(output / "classifier-pr-curve.csv", index=False)
    receipt = {
        "provenance": {
            **code_provenance(),
            "config_sha256": sha256_file(Path("docs/receipts/frozen-config.json")),
            "source_sha256": sha256_file(Path(__file__)),
            "artifact_sha256": {
                name: sha256_file(output / name)
                for name in ["earlier-year-predictions.csv", "classifier-pr-curve.csv"]
            },
        },
        "status": "exploratory; settings selected on later validation years",
        "folds": folds,
        "pooled_descriptive_regression": pooled,
        "pooled_classifier": events,
        "pooled_event_comparison": compare_event_decisions(combined),
        "configs": configs,
        "features": FEATURES,
        "ablations": ABLATIONS,
        "caveat": "Overlapping stations across folds; no independence or confirmatory significance claim",
    }
    (output / "earlier-year-summary.json").write_text(
        json.dumps(receipt, indent=2, allow_nan=False)
    )

    print_scores("Pooled earlier-year errors (descriptive)", pooled)
    print(f"Full results and provenance: {output / 'earlier-year-summary.json'}", flush=True)


if __name__ == "__main__":
    run()
