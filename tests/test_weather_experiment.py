"""Weather-fold chronology, coverage gates and target-isolation checks."""

import pandas as pd
import pytest

from chloride.data import FEATURES
from chloride.weather_data import WEATHER_FEATURES
from chloride.weather_experiment import fold_cohorts, run_fold

PARAMS = {"max_leaf_nodes": 7, "l2_regularization": 0.0, "min_samples_leaf": 30}


def cohort():
    rows = []
    for station, offset in [("A", 0), ("B", 10)]:
        for day in pd.date_range("2015-01-01", periods=60).append(
            pd.date_range("2016-01-01", periods=3)
        ):
            rows.append(
                {
                    **{name: float(day.day + offset) for name in FEATURES + WEATHER_FEATURES},
                    "station": station,
                    "date": day,
                    "year": day.year,
                    "season": "DJF",
                    "target": float(20 + day.day + offset),
                    "climate_id": "climate",
                    "weather_complete": True,
                }
            )
    return pd.DataFrame(rows)


def test_eligibility_ignores_future_counts_and_incomplete_fitting_rows():
    frame = cohort()
    keep = frame.station.eq("A") | frame.year.eq(2016) | frame.date.lt("2015-01-24")
    frame = frame.loc[keep]
    fit, forecast = fold_cohorts(frame, 2016)
    assert set(fit.station) == set(forecast.station) == {"A"}
    assert fit.date.max() < forecast.date.min()
    frame.loc[frame.station.eq("A") & frame.year.eq(2015), "weather_complete"] = False
    fit, forecast = fold_cohorts(frame, 2016)
    assert fit.empty and forecast.empty


def test_two_forecast_stations_required_before_any_model_fit(monkeypatch):
    frame = cohort()
    frame = frame.loc[~(frame.station.eq("B") & frame.year.eq(2016))]

    def forbidden(*args, **kwargs):
        pytest.fail("Insufficient fold should not fit a model")

    monkeypatch.setattr("chloride.weather_experiment.make_model", forbidden)
    result, prediction = run_fold(frame, 2016, PARAMS)
    assert result["status"].startswith("insufficient")
    assert prediction is None


def test_changing_forecast_targets_cannot_change_any_predictions():
    frame = cohort()
    original, first = run_fold(frame, 2016, PARAMS)
    frame.loc[frame.year.eq(2016), "target"] += 10000
    changed, second = run_fold(frame, 2016, PARAMS)
    assert original["status"] == changed["status"] == "evaluated"
    assert original["fitting_rows"] == 120 and original["forecast_rows"] == 6
    pd.testing.assert_frame_equal(first.drop(columns="target"), second.drop(columns="target"))
    assert original["metrics"] != changed["metrics"]
