"""Validation-only selection and frozen held-out evaluation, with paired cluster uncertainty."""

import argparse
import hashlib
import json
import platform
from importlib.metadata import version
from numbers import Integral
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from chloride.data import FEATURES
from chloride.download import sha256_file
from chloride.provenance import code_provenance

SEED = 446
OUT = Path("results")


def make_model(name, params):
    if name not in {"ridge", "boosting"}:
        raise ValueError(f"Unknown model: {name!r}. Expected ridge or boosting")
    if name == "ridge":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(**params))
    return make_pipeline(
        SimpleImputer(strategy="median"),
        HistGradientBoostingRegressor(
            random_state=SEED, early_stopping=False, max_iter=200, learning_rate=0.08, **params
        ),
    )


def estimator_manifest(configs: dict) -> dict:
    """Record resolved defaults for every preprocessing and estimator step."""
    manifest = {}
    for name in ("ridge", "boosting"):
        pipeline = make_model(name, configs[name])
        manifest[name] = [
            {
                "step": step,
                "class": type(estimator).__name__,
                "parameters": {
                    key: (
                        {"float_sentinel": "NaN"}
                        if isinstance(value, float) and np.isnan(value)
                        else value
                    )
                    for key, value in estimator.get_params(deep=False).items()
                },
            }
            for step, estimator in pipeline.steps
        ]
    return manifest


def median_predict(train, target):
    by_station = train.groupby("station").target.median()
    by_season = train.groupby(["station", "season"]).target.median()
    keys = pd.MultiIndex.from_frame(target[["station", "season"]])
    pred = pd.Series(by_season.reindex(keys).to_numpy(), index=target.index)
    pred = pred.fillna(target.station.map(by_station))
    if pred.isna().any():
        raise ValueError("Baseline cannot predict an unseen station")
    return pred.to_numpy()


def predictions(train, target, configs, save_prefix=None):
    out = target[["station", "date", "year", "season", "target", "censored"]].copy()
    out["persistence"] = target.lag1.to_numpy()
    out["seasonal_median"] = median_predict(train, target)
    for name in ["ridge", "boosting"]:
        model = make_model(name, configs[name])
        with threadpool_limits(limits=2):
            model.fit(train[FEATURES], train.target)
            out[name] = np.maximum(0, model.predict(target[FEATURES]))
        if save_prefix:
            joblib.dump(model, OUT / f"{save_prefix}_{name}.joblib")
    return out


def score(y, pred):
    return {
        "mae": float(mean_absolute_error(y, pred)),
        "rmse": float(np.sqrt(mean_squared_error(y, pred))),
    }


def select():
    d = pd.read_parquet(OUT / "features_primary.parquet")
    train, val = d[d.year.le(2020)], d[d.year.between(2021, 2022)]
    trials = []
    configs = {}
    grids = {
        "ridge": [{"alpha": x} for x in [0.1, 1.0, 10.0, 100.0, 1000.0]],
        "boosting": [
            {"max_leaf_nodes": n, "l2_regularization": r, "min_samples_leaf": 30}
            for n in [7, 15, 31]
            for r in [0.0, 10.0, 100.0]
        ],
    }
    for name, grid in grids.items():
        for params in grid:
            model = make_model(name, params)
            with threadpool_limits(limits=2):
                model.fit(train[FEATURES], train.target)
                pred = np.maximum(0, model.predict(val[FEATURES]))
            row = dict(model=name, params=params, **score(val.target, pred))
            trials.append(row)
            print(row, flush=True)
        best = min([r for r in trials if r["model"] == name], key=lambda r: r["mae"])
        configs[name] = best["params"]
    pred = predictions(train, val, configs)
    validation = {
        name: score(pred.target, pred[name])
        for name in ["persistence", "seasonal_median", "ridge", "boosting"]
    }
    frozen = {
        "seed": SEED,
        "features": FEATURES,
        "configs": configs,
        "train_rows": len(train),
        "validation_rows": len(val),
        "validation_metrics": validation,
        "trials": trials,
        "primary_feature_sha256": hashlib.sha256(
            (OUT / "features_primary.parquet").read_bytes()
        ).hexdigest(),
    }
    (OUT / "frozen-config.json").write_text(json.dumps(frozen, indent=2))
    pred.to_csv(OUT / "validation-predictions.csv", index=False)
    validation_importance(train, val, configs)
    print("Validation complete. Freeze and commit configuration before running evaluate.")


def validation_importance(train, val, configs):
    # Interpretation is computed on validation data, never used to select test-driven features.
    model = make_model("boosting", configs["boosting"])
    with threadpool_limits(limits=2):
        model.fit(train[FEATURES], train.target)
        importance = permutation_importance(
            model,
            val[FEATURES],
            val.target,
            scoring="neg_mean_absolute_error",
            n_repeats=8,
            random_state=SEED,
            n_jobs=1,
        )
    pd.DataFrame(
        {
            "feature": FEATURES,
            "mae_increase": importance.importances_mean,
            "std": importance.importances_std,
        }
    ).sort_values("mae_increase", ascending=False).to_csv(
        OUT / "validation-importance.csv", index=False
    )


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
        raise ValueError("Targets and predictions must be finite nonnegative concentrations")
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
        delta=np.abs(pred[comparator] - pred.target) - np.abs(pred.boosting - pred.target)
    )
    grouped = temp.groupby("station").delta.agg(["sum", "count"])
    rng = np.random.default_rng(SEED)
    indices = rng.integers(0, len(grouped), size=(n_boot, len(grouped)))
    values = grouped["sum"].to_numpy()[indices].sum(axis=1) / grouped["count"].to_numpy()[
        indices
    ].sum(axis=1)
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
    strongest = min(["persistence", "seasonal_median", "ridge"], key=lambda n: metrics[n]["mae"])
    intervals = {
        name: cluster_interval(pred, name) for name in ["persistence", "seasonal_median", "ridge"]
    }
    baseline_mae = metrics[strongest]["mae"]
    # Relative improvement has no meaningful denominator when a comparator is perfect.
    improvement = (1 - metrics["boosting"]["mae"] / baseline_mae) if baseline_mae > 0 else None
    return {
        "rows": len(pred),
        "stations": pred.station.nunique(),
        "metrics": metrics,
        "strongest_test_comparator": strongest,
        "boosting_relative_mae_improvement": improvement,
        "paired_station_intervals": intervals,
        "hypothesis_supported": bool(
            improvement is not None and improvement >= 0.05 and intervals[strongest]["ci95_low"] > 0
        ),
    }


def print_evaluation_summary(scenario, result):
    """Keep terminal output readable; full-precision evidence stays in evaluation.json."""
    print(f"\n{scenario}: {result['rows']:,} visits at {result['stations']:,} stations")
    print(f"{'Model':<22} {'MAE (mg/L)':>12} {'RMSE (mg/L)':>13}")
    for name, metrics in result["metrics"].items():
        print(f"{name:<22} {metrics['mae']:>12.3f} {metrics['rmse']:>13.3f}")
    conclusion = "met" if result["hypothesis_supported"] else "not met"
    print(f"MAE-improvement criterion: {conclusion}", flush=True)
    if scenario == "censor_half":
        print(
            "This cohort includes substituted targets; common-cohort results are in evaluation.json."
        )


def evaluate():
    frozen = json.loads((OUT / "frozen-config.json").read_text())
    if (
        hashlib.sha256((OUT / "features_primary.parquet").read_bytes()).hexdigest()
        != frozen["primary_feature_sha256"]
    ):
        raise ValueError("Data changed after selection; investigate before evaluation")
    primary_features = pd.read_parquet(OUT / "features_primary.parquet")
    validation_importance(
        primary_features[primary_features.year.le(2020)],
        primary_features[primary_features.year.between(2021, 2022)],
        frozen["configs"],
    )
    results, forecasts = {}, {}
    for scenario in ["primary", "lag30", "censor_half"]:
        d = pd.read_parquet(OUT / f"features_{scenario}.parquet")
        train, test = d[d.year.le(2022)], d[d.year.between(2023, 2025)]
        if scenario == "lag30":
            # The delayed-results assumption applies at the refit cutoff as well.
            train = train.loc[train.date.le(pd.Timestamp("2023-01-01") - pd.Timedelta(days=30))]
        pred = predictions(train, test, frozen["configs"], save_prefix=scenario)
        pred.to_csv(OUT / f"predictions_{scenario}.csv", index=False)
        forecasts[scenario] = pred
        results[scenario] = summarize(pred)
        print_evaluation_summary(scenario, results[scenario])
    # Paired common-cohort comparison prevents eligibility changes masquerading as model effects.
    keys = ["station", "date"]
    primary = forecasts["primary"]
    for scenario in ["lag30", "censor_half"]:
        other = forecasts[scenario]
        shared = primary[keys].merge(other[keys], on=keys, validate="one_to_one")
        results[f"{scenario}_common"] = {
            "primary": summarize(primary.merge(shared, on=keys, validate="one_to_one")),
            "sensitivity": summarize(other.merge(shared, on=keys, validate="one_to_one")),
        }
    results["provenance"] = {
        "python": platform.python_version(),
        "packages": {
            name: version(name) for name in ["numpy", "pandas", "scikit-learn", "scipy", "pyarrow"]
        },
        "estimators": estimator_manifest(frozen["configs"]),
        "feature_order": FEATURES,
        "prediction_postprocessing": "Clip negative concentrations to zero",
        "bootstrap": {
            "unit": "station",
            "replicates": 2000,
            "seed": SEED,
            "interval": "percentile",
            "estimand": "visit-weighted paired MAE difference",
        },
        **code_provenance(),
        "frozen_config_sha256": hashlib.sha256(
            (OUT / "frozen-config.json").read_bytes()
        ).hexdigest(),
    }
    seasonal = []
    for season, group in primary.groupby("season"):
        for model in ["persistence", "seasonal_median", "ridge", "boosting"]:
            seasonal.append(
                dict(season=season, model=model, n=len(group), **score(group.target, group[model]))
            )
    pd.DataFrame(seasonal).to_csv(OUT / "seasonal-errors.csv", index=False)
    artifact_names = ["frozen-config.json", "seasonal-errors.csv", "validation-importance.csv"]
    for scenario in forecasts:
        artifact_names.extend(
            [f"features_{scenario}.parquet", f"predictions_{scenario}.csv"]
            + [f"{scenario}_{model}.joblib" for model in ["ridge", "boosting"]]
        )
    results["provenance"]["artifact_sha256"] = {
        name: sha256_file(OUT / name) for name in artifact_names
    }
    results["provenance"]["source_sha256"] = {
        path.name: sha256_file(path) for path in sorted(Path(__file__).parent.glob("*.py"))
    }
    # Write the run summary last, after every referenced output has been written.
    # This manifest detects accidental stale/swapped artifacts, not malicious edits.
    (OUT / "evaluation.json").write_text(json.dumps(results, indent=2, allow_nan=False))
    print(f"\nFull results and provenance: {OUT / 'evaluation.json'}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["select", "evaluate"])
    args = parser.parse_args()
    select() if args.stage == "select" else evaluate()
