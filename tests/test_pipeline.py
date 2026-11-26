"""Network-free integration from both CSV schemas through fitting and evaluation."""

import json

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from chloride import experiment
from chloride.data import FEATURES, build_features, clean_records, eligible_stations, read_records
from chloride.experiment import predictions, summarize


def test_offline_csv_to_model_pipeline(tmp_path, monkeypatch):
    old = []
    new = []
    for number in range(3):
        station = f"{number + 1:011d}"
        for index, date in enumerate(pd.date_range("2019-01-01", "2023-12-01", freq="MS")):
            value = 40 + number * 45 + 30 * np.sin(2 * np.pi * index / 12) + index * 0.1
            if date.year <= 2020:
                old.append(
                    {
                        "STATION": "'" + station,
                        "PARM": "CLIDUR",
                        "DATE_YYYYMMDD": str(date.date()),
                        "RESULT": str(value),
                        "UNITS": "MILLIGRAM PER LITER",
                        "ANALMETHOD": "E3016A",
                        "REMARK_CODE_1": "",
                        "REMARK_CODE_2": "",
                        "VALUQUALIFI": "",
                    }
                )
            else:
                new.append(
                    {
                        "Collection Site": "'" + station,
                        "Analyte": "Chloride",
                        "Collection Date": str(date.date()),
                        "Result": str(value),
                        "Units": "mg/L",
                        "Method": "E3016",
                        "Value Qualifier": "",
                        "Remark Code": "",
                        "Detection Limit": "1.5",
                        "Result Call": "Detected",
                    }
                )
    pd.DataFrame(old).to_csv(tmp_path / "legacy.csv", index=False)
    pd.DataFrame(new).to_csv(tmp_path / "modern.csv", index=False)
    records = read_records(tmp_path, ["legacy.csv", "modern.csv"])
    coords = pd.DataFrame(
        {
            "STATION": [f"{n + 1:011d}" for n in range(3)],
            "LATITUDE": ["43", "", "45"],
            "LONGITUDE": ["-80", "-81", "-82"],
        }
    )
    visits, audit = clean_records(records, coords, ledger_path=tmp_path / "audit.csv")
    assert audit["retained_visits"] == 180
    stations = eligible_stations(visits)
    assert len(stations) == 3
    features = build_features(visits, stations)
    train = features.loc[features.year.le(2022)]
    test = features.loc[features.year.eq(2023)]
    assert train.date.max() < test.date.min()
    configs = {"ridge": {"alpha": 0.1}, "boosting": {"max_leaf_nodes": 7, "min_samples_leaf": 10}}
    monkeypatch.setattr(experiment, "OUT", tmp_path)
    forecasts = predictions(train, test, configs, save_prefix="fixture")
    assert len(forecasts) == 36
    assert forecasts[["station", "date"]].equals(test[["station", "date"]])
    result = summarize(forecasts)
    assert result["rows"] == 36 and result["stations"] == 3
    assert (
        np.isfinite(forecasts[["persistence", "seasonal_median", "ridge", "boosting"]]).all().all()
    )
    json.dumps(result, allow_nan=False)
    # Deterministic replay checks fitted estimators, not merely feature arithmetic.
    replay = predictions(train, test, configs)
    pd.testing.assert_frame_equal(forecasts, replay)
    # Exported models must include preprocessing and reproduce their recorded forecasts.
    for name in ["ridge", "boosting"]:
        restored = joblib.load(tmp_path / f"fixture_{name}.joblib")
        assert list(restored.feature_names_in_) == FEATURES
        with threadpool_limits(limits=2):
            actual = np.maximum(0, restored.predict(test[FEATURES]))
        np.testing.assert_allclose(actual, forecasts[name], rtol=1e-10, atol=1e-12)
