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


def test_invalid_availability_cannot_enable_future_information():
    import pytest

    for delay in (-1, -30, 1.5, True, "30"):
        with pytest.raises((ValueError, TypeError), match="nonnegative integer"):
            build_features(visits(), ["00000000001"], delay)


def test_duplicate_dates_must_be_resolved_before_feature_creation():
    import pytest

    duplicated = pd.concat([visits(), visits().iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate station/date"):
        build_features(duplicated, ["00000000001"])


def test_feature_order_is_independent_of_input_order():
    expected = build_features(visits(), ["00000000001"])
    shuffled = build_features(visits().sample(frac=1, random_state=2), ["00000000001"])
    pd.testing.assert_frame_equal(expected, shuffled)


def test_station_identifiers_reject_missing_or_nonnumeric_values():
    import pytest

    from chloride.data import station_id

    assert station_id(pd.Series(["'03007700702", "1"])).tolist() == ["03007700702", "00000000001"]
    assert station_id(pd.Series([123, 456])).tolist() == ["00000000123", "00000000456"]
    for bad in (None, "", "unknown", "123456789012", "12.0"):
        with pytest.raises(ValueError, match="Station IDs"):
            station_id(pd.Series([bad], dtype="string"))


def test_named_collection_sites_are_not_padded_or_matched_to_numeric_ids():
    from chloride.data import station_id

    labels = pd.Series(["'03007700702", "CR13", "Scotch River"])
    assert station_id(labels, allow_site_labels=True).tolist() == [
        "03007700702",
        "site-label:CR13",
        "site-label:Scotch River",
    ]


def test_calendar_encoding_preserves_frozen_values_across_platforms():
    from chloride.data import MONTH_COS, MONTH_SIN

    phase = 2 * np.pi * np.arange(12) / 12
    np.testing.assert_allclose(MONTH_SIN, np.sin(phase), atol=1e-15, rtol=0)
    np.testing.assert_allclose(MONTH_COS, np.cos(phase), atol=1e-15, rtol=0)
    # These two values differed by one ULP on the Linux reproduction runner.
    assert MONTH_SIN[7] == -0.4999999999999998
    assert MONTH_COS[4] == -0.49999999999999983
    d = pd.DataFrame(
        {
            "station": ["00000000001"] * 4,
            "date": pd.to_datetime(["2020-05-01", "2020-06-01", "2020-07-01", "2020-08-01"]),
            "target": [1.0, 2.0, 3.0, 4.0],
            "latitude": [43.0] * 4,
            "longitude": [-80.0] * 4,
        }
    )
    assert build_features(d, ["00000000001"]).iloc[0].month_sin == MONTH_SIN[7]
