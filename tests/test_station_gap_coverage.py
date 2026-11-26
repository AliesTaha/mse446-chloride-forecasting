"""Analytical coverage and error-accounting checks for the gap diagnostic."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

from chloride.station_models import MODELS

spec = importlib.util.spec_from_file_location(
    "gap_audit", Path(__file__).resolve().parents[1] / "scripts/audit_station_gap_coverage.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    fitting = pd.DataFrame(
        {
            "station": ["A", "A"],
            "date": pd.to_datetime(["2015-01-01", "2015-02-01"]),
            "days_since": [10, 20],
        }
    )
    forecast = pd.DataFrame(
        {
            "station": ["A"] * 4,
            "date": pd.date_range("2016-01-01", periods=4),
            "days_since": [9, 10, 20, 21],
            "target": [10.0] * 4,
        }
    )
    for name in MODELS:
        forecast[name] = [11.0, 12.0, 13.0, 14.0]
    return fitting, forecast


def test_gap_boundaries_and_error_shares_are_hand_calculable():
    fitting, forecast = fixture()
    rows = module.classify_gaps(fitting, forecast)
    assert rows.gap_group.tolist() == ["below", "within", "within", "above"]
    result = module.summarize_groups(rows)
    assert [g["rows"] for g in result["groups"]] == [1, 2, 1]
    for group, mae, squared_share in zip(
        result["groups"], [1, 2.5, 4], [1 / 30, 13 / 30, 16 / 30], strict=True
    ):
        assert group["metrics"]["ridge_station"]["mae"] == mae
        assert group["metrics"]["ridge_station"]["squared_error_share"] == pytest.approx(
            squared_share
        )
    forecast["target"] = 999.0
    changed = module.classify_gaps(fitting, forecast)
    assert changed.gap_group.equals(rows.gap_group)


def test_empty_groups_and_perfect_predictions_do_not_imply_measured_zero_errors():
    fitting, forecast = fixture()
    forecast = forecast.iloc[[1]].copy()
    for name in MODELS:
        forecast[name] = forecast.target
    result = module.summarize_groups(module.classify_gaps(fitting, forecast))
    for group in result["groups"]:
        metric = group["metrics"]["ridge_station"]
        assert metric["squared_error_share"] is None
        assert metric["absolute_error_share"] is None
        assert metric["mae"] == (0 if group["rows"] else None)


def test_unseen_station_or_overlapping_fitting_dates_are_rejected():
    fitting, forecast = fixture()
    forecast.loc[0, "station"] = "B"
    with pytest.raises(ValueError, match="fitting gap range"):
        module.classify_gaps(fitting, forecast)
    forecast.loc[0, "station"] = "A"
    fitting.loc[0, "date"] = forecast.date.max()
    with pytest.raises(ValueError, match="strictly precede"):
        module.classify_gaps(fitting, forecast)
