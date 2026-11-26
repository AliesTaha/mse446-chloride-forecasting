"""Weather verification rejects corrupted outputs even with refreshed hashes."""

import json

import pandas as pd
import pytest

from chloride import verify_weather, weather_experiment
from chloride.data import FEATURES
from chloride.download import sha256_file
from chloride.weather_data import WEATHER_FEATURES


@pytest.fixture
def generated(tmp_path, monkeypatch):
    rows = []
    for station in ["A", "B"]:
        for year in range(2015, 2021):
            for day in pd.date_range(f"{year}-01-01", periods=60 if year == 2015 else 3):
                rows.append(
                    {
                        **{name: float(day.day) for name in FEATURES + WEATHER_FEATURES},
                        "station": station,
                        "date": day,
                        "history_date": day - pd.Timedelta(days=30),
                        "year": year,
                        "season": "DJF",
                        "target": float(day.day + 20),
                        "climate_id": "CLIMATE",
                        "weather_complete": True,
                    }
                )
    frame = pd.DataFrame(rows)
    acquisition = {"selection": [{"within_25_km": True}] * 2, "sources": [{}]}
    monkeypatch.setattr(weather_experiment, "replay_inputs", lambda: (frame, acquisition))
    monkeypatch.setattr(verify_weather, "replay_inputs", lambda: (frame, acquisition))
    monkeypatch.setattr(weather_experiment, "OUT", tmp_path)
    weather_experiment.main()
    reference = tmp_path / "reference.json"
    reference.write_bytes((tmp_path / "summary.json").read_bytes())
    return tmp_path, reference


def test_valid_serialized_weather_run(generated):
    root, reference = generated
    assert verify_weather.verify(root, reference)["forecast_rows"] == 30


@pytest.mark.parametrize("corruption", ["cohort", "date", "row_loss", "prediction", "baseline"])
def test_corruption_fails_even_when_artifact_checksum_is_updated(generated, corruption):
    root, reference = generated
    name = "cohort.csv" if corruption == "cohort" else "predictions.csv"
    path = root / name
    frame = pd.read_csv(path)
    if corruption == "cohort":
        frame.loc[0, "precipitation_sum_7d"] += 100
    elif corruption == "date":
        frame.loc[0, "date"] = "2016-12-01"
    elif corruption == "row_loss":
        frame = frame.iloc[1:]
    elif corruption == "prediction":
        frame.loc[0, "boosting_weather"] += 100
    else:
        frame.loc[0, "seasonal_median"] += 100
    frame.to_csv(path, index=False)
    summary_path = root / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary["artifact_sha256"][name] = sha256_file(path)
    summary_path.write_text(json.dumps(summary))
    with pytest.raises(ValueError, match="Weather"):
        verify_weather.verify(root, reference)
