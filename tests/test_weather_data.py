"""Analytical weather windows and fixed pilot-selection boundaries."""

import json

import numpy as np
import pandas as pd
import pytest

from chloride.weather_data import add_weather_windows, decode_daily, select_pilot


def station(identifier, longitude=-80, first="2000-01-01", last="2020-01-01"):
    return {
        "id": identifier,
        "geometry": {"coordinates": [longitude, 43]},
        "properties": {"DLY_FIRST_DATE": first, "DLY_LAST_DATE": last},
    }


def test_pilot_uses_early_counts_and_does_not_replace_distant_matches():
    rows = [
        {"station": f"{i:02}", "year": 2015, "latitude": 43 if i > 1 else 60, "longitude": -80}
        for i in range(1, 22)
        for _ in range(24)
    ]
    rows += [{"station": "future", "year": 2020, "latitude": 43, "longitude": -80}] * 100
    selected = select_pilot(pd.DataFrame(rows), [station("B"), station("A")])
    assert [r["station"] for r in selected] == [f"{i:02}" for i in range(1, 21)]
    assert not selected[0]["within_25_km"]
    assert all(r["climate_id"] == "A" for r in selected)  # stable exact-distance tie
    assert all(r["training_rows"] == 24 for r in selected)


def test_inventory_must_cover_whole_training_span():
    features = pd.DataFrame(
        {
            "station": ["1"] * 24,
            "year": [2015] * 24,
            "latitude": [43.0] * 24,
            "longitude": [-80.0] * 24,
        }
    )
    selected = select_pilot(
        features,
        [
            station("late", first="2014-01-01"),
            station("early_end", last="2014-01-01"),
            station("valid", longitude=-80.1),
        ],
    )
    assert selected[0]["climate_id"] == "valid"
    features.loc[0, "latitude"] = 44  # ambiguous location is ineligible, not guessed
    assert select_pilot(features, [station("valid")]) == []


def observation(day="2010-01-01", **changes):
    return {
        "properties": {
            "LOCAL_DATE": day,
            "CLIMATE_IDENTIFIER": "A",
            "TOTAL_PRECIPITATION": 2.0,
            "MEAN_TEMPERATURE": -3.0,
            "TOTAL_PRECIPITATION_FLAG": None,
            "MEAN_TEMPERATURE_FLAG": "",
            **changes,
        }
    }


def test_flags_and_invalid_values_preserve_missingness():
    records = [
        observation(),
        observation("2010-01-02", TOTAL_PRECIPITATION_FLAG="T"),
        observation("2010-01-03", TOTAL_PRECIPITATION=-1),
        observation("2010-01-04", MEAN_TEMPERATURE=None),
        observation("2010-01-05", TOTAL_PRECIPITATION=float("inf")),
    ]
    daily = decode_daily(json.dumps({"features": records}), "A")
    assert daily.loc[0, "precipitation"] == 2
    assert daily.loc[0, "temperature"] == -3
    assert daily.loc[[1, 2, 4], "precipitation"].isna().all()
    assert pd.isna(daily.loc[3, "temperature"])


@pytest.mark.parametrize("problem", ["duplicate", "station", "date", "pagination"])
def test_invalid_response_fails_instead_of_shortening_series(problem):
    content = {"features": [observation()]}
    if problem == "duplicate":
        content["features"].append(observation())
    elif problem == "station":
        content["features"] = [observation(CLIMATE_IDENTIFIER="B")]
    elif problem == "date":
        content["features"] = [observation("2021-01-01")]
    else:
        content["links"] = [{"rel": "next", "href": "https://example.invalid/next"}]
    with pytest.raises(ValueError):
        decode_daily(json.dumps(content), "A")


@pytest.mark.parametrize("missing", [None, "absent", "null"])
def test_windows_exclude_recent_days_and_require_all_seven(missing):
    features = pd.DataFrame(
        {"station": ["1"], "year": [2010], "date": pd.to_datetime(["2010-01-10"])}
    )
    selected = [{"station": "1", "climate_id": "A", "within_25_km": True}]
    daily = pd.DataFrame(
        {
            "climate_id": ["A"] * 10,
            "date": pd.date_range("2010-01-01", periods=10),
            "precipitation": list(range(1, 9)) + [10000, 10000],
            "temperature": list(range(-3, 5)) + [10000, 10000],
        }
    )
    if missing == "absent":
        daily = daily.drop(index=2)
    elif missing == "null":
        daily.loc[2, "precipitation"] = np.nan
    row = add_weather_windows(features, selected, daily).iloc[0]
    if missing is None:
        assert row.precipitation_sum_7d == 35
        assert row.temperature_mean_7d == 1
        assert row.weather_complete
    else:
        assert not row.weather_complete
        assert pd.isna(row.precipitation_sum_7d)
        assert pd.isna(row.temperature_mean_7d)
