import numpy as np
import pandas as pd
import pytest

from chloride.historical_selection import compare_same_cohort, run_fold, select_past_configs


def test_outer_target_cannot_change_selection_or_its_own_prediction():
    rows = []
    for station in range(3):
        for timestamp in pd.date_range("2012-01-01", "2016-12-01", freq="MS"):
            rows.append(
                {
                    "station": str(station),
                    "date": timestamp,
                    "year": timestamp.year,
                    "target": 30
                    + 20 * station
                    + timestamp.month / 10
                    + 2 * (timestamp.year - 2012),
                    "latitude": 43.0 + station,
                    "longitude": -80.0,
                    "censored": False,
                }
            )
    visits = pd.DataFrame(rows)
    grids = {
        "ridge": [{"alpha": 0.1}, {"alpha": 1000.0}],
        "boosting": [{"max_leaf_nodes": 3, "min_samples_leaf": 5}],
    }
    before, metadata = run_fold(visits, 2016, grids)
    changed = visits.copy()
    # The final visit cannot affect later history because there are no later forecasts.
    changed.loc[changed.date.eq(pd.Timestamp("2016-12-01")), "target"] = 5000
    after, changed_metadata = run_fold(changed, 2016, grids)
    assert metadata["inner_fit_end_year"] == 2014
    assert metadata["inner_validation_year"] == metadata["outer_fit_end_year"] == 2015
    assert metadata["forecast_rows"] == 36
    assert metadata["selected_configs"] == changed_metadata["selected_configs"]
    assert metadata["inner_trials"] == changed_metadata["inner_trials"]
    columns = ["persistence", "seasonal_median", "ridge", "boosting"]
    np.testing.assert_array_equal(before[columns], after[columns])
    for name, selected in metadata["selected_configs"].items():
        trials = [trial for trial in metadata["inner_trials"] if trial["model"] == name]
        assert selected == min(trials, key=lambda trial: trial["mae"])["params"]


def test_selection_rejects_overlapping_time_windows():
    frame = pd.DataFrame({"date": pd.to_datetime(["2015-01-01"])})
    with pytest.raises(ValueError, match="must precede"):
        select_past_configs(frame, frame, {})


def test_strategy_comparison_requires_identical_visits_and_targets():
    frame = pd.DataFrame(
        {
            "station": ["one", "two"],
            "date": pd.to_datetime(["2016-01-01", "2016-02-01"]),
            "target": [10.0, 20.0],
            "persistence": [9.0, 18.0],
            "seasonal_median": [11.0, 19.0],
            "ridge": [12.0, 19.0],
            "boosting": [8.0, 19.0],
        }
    )
    comparison = compare_same_cohort(frame, frame.iloc[::-1])
    assert all(item["mae_change_historical_minus_fixed"] == 0 for item in comparison.values())
    altered = frame.copy()
    altered.loc[0, "station"] = "different"
    with pytest.raises(ValueError, match="cohorts differ"):
        compare_same_cohort(frame, altered)
    altered = frame.copy()
    altered.loc[0, "target"] = 999
    with pytest.raises(ValueError, match="targets differ"):
        compare_same_cohort(frame, altered)


@pytest.mark.parametrize("corruption", ["chronology", "winner", "missing_candidate"])
def test_selection_receipt_rejects_inconsistent_decisions(corruption):
    import json
    from pathlib import Path

    from chloride.verify_historical_selection import verify_selections

    receipt = json.loads(
        (
            Path(__file__).resolve().parents[1] / "docs/receipts/historical-selection-summary.json"
        ).read_text()
    )
    verify_selections(receipt)
    fold = receipt["folds"][0]
    if corruption == "chronology":
        fold["inner_validation_year"] = fold["forecast_year"]
        message = "Invalid selection chronology"
    elif corruption == "winner":
        fold["selected_configs"]["ridge"] = {"alpha": 1000.0}
        message = "not the validation MAE minimum"
    else:
        fold["inner_trials"].pop()
        message = "Incomplete or reordered"
    with pytest.raises(ValueError, match=message):
        verify_selections(receipt)
