"""Temporal and cross-station isolation contracts for the local-model comparison."""

import numpy as np
import pandas as pd
import pytest

from chloride.station_models import MODELS, cohorts, fit_predict, summarize


def visits():
    rows = []
    for station, offset in [("A", 10), ("B", 70)]:
        for i, timestamp in enumerate(pd.date_range("2012-01-01", "2016-12-01", freq="MS")):
            rows.append(
                {
                    "station": station,
                    "date": timestamp,
                    "year": timestamp.year,
                    "target": offset + i / 3 + (i % 5) ** 2,
                    "latitude": 43.0,
                    "longitude": -80.0,
                    "censored": False,
                }
            )
    return pd.DataFrame(rows)


def test_last_forecast_target_cannot_change_predictions():
    original = visits()
    fit, forecast, details = cohorts(original, 2016)
    before = fit_predict(fit, forecast)
    changed = original.copy()
    changed.loc[changed.date.eq(pd.Timestamp("2016-12-01")), "target"] = 10000
    fit2, forecast2, details2 = cohorts(changed, 2016)
    after = fit_predict(fit2, forecast2)
    assert details == details2
    np.testing.assert_array_equal(before[list(MODELS)], after[list(MODELS)])
    assert summarize(before)["metrics"] != summarize(after)["metrics"]


def test_other_station_fitting_labels_cannot_change_local_predictions():
    original = visits()
    fit, forecast, _ = cohorts(original, 2016)
    before = fit_predict(fit, forecast)
    changed = original.copy()
    changed.loc[changed.station.eq("B") & changed.year.lt(2016), "target"] += 500
    fit2, forecast2, _ = cohorts(changed, 2016)
    after = fit_predict(fit2, forecast2)
    np.testing.assert_array_equal(
        before.loc[before.station.eq("A"), "ridge_station"],
        after.loc[after.station.eq("A"), "ridge_station"],
    )


def test_extra_gate_uses_fitting_feature_rows_not_forecast_counts():
    original = visits()
    thin = original.loc[original.station.eq("A") & original.date.ge("2013-11-01")].copy()
    thin["station"] = "thin"
    combined = pd.concat([original, thin], ignore_index=True)
    fit, forecast, details = cohorts(combined, 2016)
    assert details["fitting_counts"]["thin"] == 23
    assert "thin" not in set(fit.station) | set(forecast.station)
    more_forecasts = thin.loc[thin.year.eq(2016)].copy()
    more_forecasts["date"] += pd.Timedelta(days=10)
    fit2, forecast2, details2 = cohorts(pd.concat([combined, more_forecasts]), 2016)
    assert details2["eligible_stations"] == details["eligible_stations"]
    assert len(fit2) == len(fit) and len(forecast2) == len(forecast)
    # One additional past observation supplies the 24th fitting feature row.
    extra = thin.iloc[[0]].copy()
    extra["date"] = pd.Timestamp("2013-10-01")
    fit3, forecast3, details3 = cohorts(pd.concat([combined, extra]), 2016)
    assert details3["fitting_counts"]["thin"] == 24
    assert "thin" in set(fit3.station) & set(forecast3.station)


def test_overlapping_fit_dates_are_rejected():
    fit, forecast, _ = cohorts(visits(), 2016)
    fit.loc[fit.index[-1], "date"] = forecast.date.min()
    with pytest.raises(ValueError, match="must precede"):
        fit_predict(fit, forecast)


def test_scoring_checks_raw_to_clipped_prediction_consistency():
    fit, forecast, _ = cohorts(visits(), 2016)
    predictions = fit_predict(fit, forecast)
    predictions.loc[predictions.index[0], "ridge_station_raw"] = -10
    predictions.loc[predictions.index[0], "ridge_station"] = 0
    assert summarize(predictions)["negative_predictions_clipped"]["ridge_station"] >= 1
    predictions.loc[predictions.index[0], "ridge_station"] = 1
    with pytest.raises(ValueError, match="zero clipping"):
        summarize(predictions)


@pytest.fixture
def five_fold_evidence():
    from chloride.station_models import (
        ALPHA,
        FEATURES,
        MINIMUM_FITTING_ROWS,
        station_year_comparison,
    )

    original = visits()
    # Extend the teaching data so every declared forecast year is available.
    extension = original.copy()
    extension["date"] += pd.DateOffset(years=5)
    extension["year"] = extension.date.dt.year
    original = pd.concat([original, extension], ignore_index=True)
    forecasts, folds = [], []
    for year in range(2016, 2021):
        fit, forecast, details = cohorts(original, year)
        pred = fit_predict(fit, forecast)
        pred["fit_end_year"] = year - 1
        forecasts.append(pred)
        folds.append(details | summarize(pred))
    pred = pd.concat(forecasts, ignore_index=True)
    summary = {
        "features": FEATURES,
        "alpha": ALPHA,
        "minimum_fitting_rows": MINIMUM_FITTING_ROWS,
        "folds": folds,
        "pooled_descriptive": summarize(pred),
        "station_year_comparison": station_year_comparison(pred),
    }
    return original, summary, pred


@pytest.mark.parametrize(
    "corruption", [None, "drop_visit", "feature", "baseline", "fit_count", "year"]
)
def test_reconstruction_rejects_inconsistent_saved_evidence(five_fold_evidence, corruption):
    from chloride.verify_station_models import verify_predictions

    original, summary, pred = five_fold_evidence
    if corruption is None:
        verify_predictions(summary, pred, original)
        return
    if corruption == "drop_visit":
        pred = pred.iloc[1:].copy()
    elif corruption == "feature":
        pred.loc[0, "lag1"] += 1
    elif corruption == "baseline":
        pred.loc[0, "seasonal_median"] += 1
    elif corruption == "fit_count":
        pred.loc[0, "station_training_rows"] += 1
    else:
        pred.loc[0, "year"] = 2020
    with pytest.raises(ValueError):
        verify_predictions(summary, pred, original)


def test_station_year_counts_keep_years_separate_and_define_numeric_ties():
    from chloride.station_models import station_year_comparison

    predictions = pd.DataFrame(
        {
            "station": ["A", "A", "A", "B"],
            "year": [2016, 2016, 2017, 2016],
            "target": [0.0, 0.0, 0.0, 0.0],
            "ridge_pooled": [0.0, 10.0, 3.0, 1.0],
            "ridge_station": [4.0, 4.0, 3.0 + 5e-11, 3.0],
        }
    )
    result = station_year_comparison(predictions)
    # A/2016: mean errors 4 versus 5; A/2017: numeric tie; B/2016: 3 versus 1.
    assert result["groups"] == 3
    assert result["local_lower_mae"] == 1
    assert result["local_higher_mae"] == 1
    assert result["tied_within_tolerance"] == 1
