"""Analytical checks for visit-weighted spatial-block resampling."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "spatial_uncertainty",
    Path(__file__).resolve().parents[1] / "scripts/audit_spatial_uncertainty.py",
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def frame():
    return pd.DataFrame(
        {
            "station": ["A", "B", "C"],
            "date": pd.to_datetime(["2023-01-01"] * 3),
            "target": [20.0, 20.0, 20.0],
            "boosting": [20.0, 20.0, 20.0],
            "seasonal_median": [20.0, 20.0, 29.0],
            "latitude": [43.1, 43.2, 45.1],
            "longitude": [-80.1, -80.2, -80.1],
        }
    )


def test_whole_cells_keep_visit_weights_and_row_order_does_not_matter():
    # A and B share a cell. The four equiprobable cell draws have means
    # 0, 3, 3, 9; averaging cell means instead would give 4.5 rather than 3.
    result = audit.spatial_interval(frame(), 1.0, 0.0, 0.0)
    assert result["difference_median_minus_boosting"] == 3.0
    assert result["occupied_cells"] == 2
    assert result["ci95_low"] == 0.0 and result["ci95_high"] == 9.0
    assert result["stations_per_cell"] == {"min": 1, "median": 1.5, "max": 2}
    assert audit.spatial_interval(frame().iloc[::-1], 1.0, 0.0, 0.0) == result


@pytest.mark.parametrize("problem", ["missing", "conflict", "single_cell"])
def test_invalid_spatial_groups_fail_without_dropping_stations(problem):
    data = frame()
    if problem == "missing":
        data.loc[0, "latitude"] = float("nan")
        message = "finite coordinates"
    elif problem == "conflict":
        data.loc[1, "station"] = "A"
        data.loc[1, "date"] = pd.Timestamp("2023-02-01")
        message = "one coordinate pair"
    else:
        data["latitude"] = 43.1
        message = "at least two occupied cells"
    with pytest.raises(ValueError, match=message):
        audit.spatial_interval(data, 1.0, 0.0, 0.0)
