"""Forecast models and chronological earlier-year comparisons."""

from numbers import Real
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    average_precision_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

SEED = 446
from .preprocessing import FEATURES, build_features, eligible_stations


def make_model(name, params):
    if name not in {"ridge", "boosting"}:
        raise ValueError(f"Unknown model: {name!r}. Expected ridge or boosting")
    if name == "ridge":
        return make_pipeline(
            SimpleImputer(strategy="median"), StandardScaler(), Ridge(**params)
        )
    return make_pipeline(
        SimpleImputer(strategy="median"),
        HistGradientBoostingRegressor(
            random_state=SEED,
            early_stopping=False,
            max_iter=200,
            learning_rate=0.08,
            **params,
        ),
    )


def median_predict(train, target):
    by_station = train.groupby("station").target.median()
    by_season = train.groupby(["station", "season"]).target.median()
    keys = pd.MultiIndex.from_frame(target[["station", "season"]])
    pred = pd.Series(by_season.reindex(keys).to_numpy(), index=target.index)
    pred = pred.fillna(target.station.map(by_station))
    if pred.isna().any():
        raise ValueError("Baseline cannot predict an unseen station")
    return pred.to_numpy()


def score(y, pred):
    return {
        "mae": float(mean_absolute_error(y, pred)),
        "rmse": float(np.sqrt(mean_squared_error(y, pred))),
    }


def predictions(train, target, configs):
    out = target[["station", "date", "year", "season", "target", "censored"]].copy()
    out["persistence"] = target.lag1.to_numpy()
    out["seasonal_median"] = median_predict(train, target)
    for name in ["ridge", "boosting"]:
        model = make_model(name, configs[name])
        with threadpool_limits(limits=2):
            model.fit(train[FEATURES], train.target)
            out[name] = np.maximum(0, model.predict(target[FEATURES]))
    return out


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
        raise ValueError(
            "Event labels and probabilities must be matching nonempty vectors"
        )
    if not np.isin(truth, [False, True]).all():
        raise ValueError(
            "Event labels must be observed binary values (0/1 or False/True)"
        )
    if (
        isinstance(threshold, (bool, np.bool_))
        or not isinstance(threshold, Real)
        or not np.isfinite(threshold)
        or not 0 <= threshold <= 1
    ):
        raise ValueError("Decision threshold must be a finite number in [0, 1]")
    truth = truth.astype(bool)
    if (
        not np.isfinite(probability).all()
        or ((probability < 0) | (probability > 1)).any()
    ):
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
