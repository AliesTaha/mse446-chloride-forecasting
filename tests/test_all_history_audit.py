"""Check the independent audit with analytical fixtures and corrupted features."""

import csv
import importlib.util
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "all_history_audit", Path(__file__).resolve().parents[1] / "scripts/audit_all_history.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_legacy_primary_exclusions_and_verified_duplicate_median(tmp_path):
    base = {
        "STATION": "'1",
        "PARM": "CLIDUR",
        "DATE_YYYYMMDD": "2020-01-01",
        "RESULT": "99",
        "UNITS": "MILLIGRAM PER LITER",
        "REMARK_CODE_1": "",
        "REMARK_CODE_2": "",
        "VALUQUALIFI": "",
    }
    changes = [
        {},  # unverified 99 loses to verified records
        {"RESULT": "10", "REMARK_CODE_1": "RRV"},
        {"RESULT": "14", "REMARK_CODE_2": "RRV"},
        {"RESULT": "500", "VALUQUALIFI": "UHT"},
        {"RESULT": "2", "VALUQUALIFI": "< T"},
        {"DATE_YYYYMMDD": "2009-01-01"},
        {"DATE_YYYYMMDD": "not-a-date"},
        {"RESULT": "inf"},
        {"PARM": "FWPH"},
    ]
    with (tmp_path / "legacy.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(base))
        writer.writeheader()
        writer.writerows(base | update for update in changes)
    visits, counts = audit.independent_visits(tmp_path, ["legacy.csv"])
    assert visits == {("00000000001", date(2020, 1, 1)): 12.0}
    assert counts == {"source_chloride_rows": 8, "excluded_rows": 5}


@pytest.mark.parametrize("field", [None, "lag1", "lag_std", "history_date", "target"])
def test_every_history_field_uses_strictly_earlier_visits(field):
    days = [date(2020, month, 1) for month in range(1, 6)]
    visits = {("1", day): value for day, value in zip(days, [10, 20, 30, 999, 5000], strict=True)}
    frame = pd.DataFrame(
        {
            "station": ["1"],
            "date": pd.to_datetime(["2020-04-01"]),
            "history_date": pd.to_datetime(["2020-03-01"]),
            "target": [999.0],
            "lag1": [30.0],
            "lag2": [20.0],
            "lag3": [10.0],
            "lag_mean": [20.0],
            "lag_std": [10.0],
            "days_since": [31],
        }
    )
    if field is None:
        assert audit.reconcile_history(visits, frame) == 1
    else:
        frame.loc[0, field] = pd.Timestamp("2020-04-01") if field == "history_date" else 7000
        with pytest.raises(ValueError, match=f"Independent {field} mismatch"):
            audit.reconcile_history(visits, frame)


def test_coordinate_duplicates_conflicts_and_missing_pairs(tmp_path):
    source = tmp_path / "stations.csv"
    source.write_text(
        "STATION,LATITUDE,LONGITUDE\n'1,43,-80\n00000000001,43,-80\n2,44,-81\n2,,\n3,,\n",
        encoding="utf-8-sig",
    )
    pairs = audit.independent_coordinates(source)
    assert pairs["00000000001"] == (43.0, -80.0)
    assert "00000000002" not in pairs
    assert all(pd.isna(value) for value in pairs["00000000003"])


@pytest.mark.parametrize("field", [None, "latitude", "longitude", "month_sin", "month_cos", "year"])
def test_location_and_quarter_year_encodings(field):
    # January, April, July, October have analytically known unit-circle values.
    frame = pd.DataFrame(
        {
            "station": ["1"] * 4,
            "date": pd.to_datetime(["2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01"]),
            "latitude": [43.0] * 4,
            "longitude": [-80.0] * 4,
            "month_sin": [0.0, 1.0, 0.0, -1.0],
            "month_cos": [1.0, 0.0, -1.0, 0.0],
            "year": [2023] * 4,
        }
    )
    pairs = {"1": (43.0, -80.0)}
    if field is None:
        assert audit.reconcile_location_calendar(pairs, frame) == 4
    else:
        frame.loc[2, field] += 1
        with pytest.raises(ValueError, match=f"Independent {field} mismatch"):
            audit.reconcile_location_calendar(pairs, frame)


def test_missing_coordinate_is_not_silently_replaced():
    frame = pd.DataFrame(
        {
            "station": ["missing"],
            "date": pd.to_datetime(["2023-01-01"]),
            "latitude": [float("nan")],
            "longitude": [float("nan")],
            "month_sin": [0.0],
            "month_cos": [1.0],
            "year": [2023],
        }
    )
    assert audit.reconcile_location_calendar({}, frame) == 1
    frame.loc[0, "latitude"] = 43.0
    with pytest.raises(ValueError, match="Independent latitude mismatch"):
        audit.reconcile_location_calendar({}, frame)
