import numpy as np
import pandas as pd

from chloride.data import build_features, clean_records, eligible_stations


def visits():
    dates = pd.to_datetime(
        ["2020-01-01", "2020-01-10", "2020-02-01", "2020-03-01", "2023-01-01", "2023-02-01"]
    )
    return pd.DataFrame(
        {
            "station": ["00000000001"] * 6,
            "date": dates,
            "target": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0],
            "year": dates.year,
            "latitude": 43.0,
            "longitude": -80.0,
            "censored": False,
        }
    )


def test_current_and_future_targets_cannot_change_features():
    d = visits()
    before = build_features(d, ["00000000001"])
    poisoned = d.copy()
    poisoned.loc[poisoned.date.ge("2023-01-01"), "target"] = 1e9
    after = build_features(poisoned, ["00000000001"])
    cols = ["lag1", "lag2", "lag3", "lag_mean", "lag_std", "days_since"]
    a = before.loc[before.date.le("2023-01-01"), cols]
    b = after.loc[after.date.le("2023-01-01"), cols]
    pd.testing.assert_frame_equal(a, b)
    # Earlier observed test labels ARE available at the next forecast.
    assert before.iloc[-1].lag1 == 50
    assert after.iloc[-1].lag1 == 1e9
    assert before.iloc[0].lag_std == 10


def test_thirty_day_availability_boundary():
    out = build_features(visits(), ["00000000001"], 30)
    assert out.days_since.ge(30).all()
    assert (out.history_date < out.date).all()
    assert out.iloc[-1].lag1 == 50  # January 1 is 31 days before February 1.


def test_eligibility_ignores_test_counts():
    d = visits()
    assert eligible_stations(d, 5) == []  # Only four training readings, not six.
    assert eligible_stations(d, 4) == ["00000000001"]


def test_quality_censoring_and_duplicate_priority():
    d = pd.DataFrame(
        {
            "station": ["00000000001"] * 4,
            "date": pd.to_datetime(["2020-01-01"] * 3 + ["2020-02-01"]),
            "reported": [10.0, 12.0, 999.0, 2.0],
            "limit": [10.0, 12.0, 999.0, 2.0],
            "censored": [False, False, False, True],
            "quality_ok": [True, True, False, True],
            "verified": [False, True, False, False],
            "qualifiers": ["", "RRV", "UHT", "<MDL"],
        }
    )
    coords = pd.DataFrame({"STATION": ["00000000001"], "LATITUDE": ["43"], "LONGITUDE": ["-80"]})
    primary, _ = clean_records(d, coords)
    assert primary.target.tolist() == [12.0]
    half, _ = clean_records(d, coords, "half_limit")
    assert half.target.tolist() == [12.0, 1.0]
    assert not np.isnan(half.latitude).any()
