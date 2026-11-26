import pandas as pd

from chloride.diagnostics import error_groups, select_trace_stations


def test_trace_selection_uses_training_coverage_and_stable_tie_break():
    frame = pd.DataFrame({"station": ["b", "a", "b", "a", "c"], "target": [1, 999, 2, 999, 10000]})
    assert select_trace_stations(frame, 2) == ["a", "b"]
    frame["target"] = 0
    assert select_trace_stations(frame, 2) == ["a", "b"]


def test_group_metrics_keep_counts_and_tail_errors():
    frame = pd.DataFrame(
        {
            "station": ["a", "a", "b"],
            "year": [2023] * 3,
            "target": [0.0, 0.0, 0.0],
            "persistence": [1.0, 1.0, 10.0],
            "seasonal_median": [1.0, 1.0, 10.0],
            "ridge": [1.0, 1.0, 10.0],
            "boosting": [1.0, 1.0, 10.0],
        }
    )
    out = error_groups(frame, "year")
    assert out.visits.eq(3).all()
    assert out.stations.eq(2).all()
    assert out.mae.eq(4).all()
    assert out.median_absolute_error.eq(1).all()
