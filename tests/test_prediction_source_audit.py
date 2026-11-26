"""Independent audit fixtures emphasize raw-source quality and temporal boundaries."""

import csv
import importlib.util
from datetime import date
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "prediction_source_audit",
    Path(__file__).resolve().parents[1] / "scripts/audit_prediction_sources.py",
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def write_source(path, changes):
    base = {
        "Collection Site": "'1",
        "Analyte": "Chloride",
        "Collection Date": "2023-01-01",
        "Result": "50",
        "Units": "mg/L",
        "Result Call": "Detected",
        "Method": "laboratory",
        "Value Qualifier": "",
        "Remark Code": "",
    }
    with path.open("w", newline="", encoding="cp1252") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(base))
        writer.writeheader()
        writer.writerows([{**base, **change} for change in changes])


def test_raw_reconciliation_respects_quality_priority_and_median(tmp_path):
    path = tmp_path / "source.csv"
    write_source(
        path,
        [
            {"Result": "9000"},
            {"Result": "5", "Remark Code": "RRV"},
            {"Result": "7", "Remark Code": "RRV"},
            {"Result": "999", "Result Call": "BDL"},
            {"Result": "999", "Value Qualifier": "<"},
            {"Result": "999", "Remark Code": "UNKNOWN"},
            {"Result": "999", "Analyte": "Sodium"},
        ],
    )
    visits = audit.read_modern_visits(tmp_path, [path.name])
    visit = visits[("00000000001", date(2023, 1, 1))]
    assert visit["target"] == 6
    assert visit["lower_priority_records"] == 1
    assert [row["source_record"] for row in visit["selected_records"]] == [2, 3]


def test_raw_audit_refuses_unexpected_units(tmp_path):
    path = tmp_path / "source.csv"
    write_source(path, [{"Units": "µg/L"}])
    with pytest.raises(ValueError, match="Unexpected chloride units"):
        audit.read_modern_visits(tmp_path, [path.name])


def test_history_trace_excludes_current_and_future_measurements():
    visits = {("station", date(2023, month, 1)): {"target": month * 10} for month in range(1, 6)}
    history = audit.prior_history(visits, "station", date(2023, 4, 1))
    assert [row["target"] for row in history] == [30, 20, 10]
    with pytest.raises(ValueError, match="three prior visits"):
        audit.prior_history(visits, "station", date(2023, 3, 1))
