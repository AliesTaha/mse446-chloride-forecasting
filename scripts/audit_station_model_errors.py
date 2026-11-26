"""Trace the three largest 2020 local-Ridge squared errors without changing models.

This post-inspection diagnostic replays each fitted linear prediction and checks
its inputs against independent CSV reconstruction. Linear terms explain a fitted
calculation in its chosen parameterization, not physical or causal importance.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from audit_all_history import independent_visits
from threadpoolctl import threadpool_limits

from chloride.download import sha256_file
from chloride.experiment import make_model
from chloride.provenance import code_provenance
from chloride.station_models import ALPHA, FEATURES, OUT, cohorts, load_visits
from chloride.verify import compare_values
from chloride.verify_station_models import verify_predictions


def audit():
    summary_path = OUT / "summary.json"
    prediction_path = OUT / "predictions.csv"
    summary = json.loads(summary_path.read_text())
    if sha256_file(prediction_path) != summary["provenance"]["prediction_sha256"]:
        raise ValueError("Station-model prediction checksum mismatch")
    reference = json.loads(Path("docs/receipts/station-model-summary.json").read_text())
    differences = compare_values(
        {k: v for k, v in summary.items() if k != "provenance"},
        {k: v for k, v in reference.items() if k != "provenance"},
    )
    if differences:
        raise ValueError(f"Station-model scientific results differ: {differences}")
    pred = pd.read_csv(prediction_path, dtype={"station": str}, parse_dates=["date"])
    visits = load_visits()
    verify_predictions(summary, pred, visits)
    independent, _ = independent_visits(Path("data/raw"))
    fitting, forecasts, _ = cohorts(visits, 2020)
    loss = (pred.ridge_station - pred.target) ** 2
    cohort = pred.loc[pred.year.eq(2020)].assign(squared_error=loss)
    if len(cohort) < 3 or cohort.squared_error.sum() <= 0:
        raise ValueError("The diagnostic requires three forecast rows and nonzero squared loss")
    selected = cohort.sort_values(
        ["squared_error", "station", "date"], ascending=[False, True, True]
    ).head(3)
    cases = []
    for row in selected.itertuples():
        train = fitting.loc[fitting.station.eq(row.station)]
        forecast = forecasts.loc[forecasts.station.eq(row.station) & forecasts.date.eq(row.date)]
        key = (row.station, row.date.date())
        history_keys = sorted(
            [key_ for key_ in independent if key_[0] == row.station and key_[1] < key[1]],
            key=lambda key_: key_[1],
            reverse=True,
        )[:3]
        if len(history_keys) != 3 or independent[key] != row.target:
            raise ValueError("Independent source target/history mismatch")
        history = [independent[key_] for key_ in history_keys]
        if not np.array_equal(history, forecast[["lag1", "lag2", "lag3"]].iloc[0]):
            raise ValueError("Independent source lags differ")
        if (key[1] - history_keys[0][1]).days != row.days_since:
            raise ValueError("Independent elapsed days differ")
        model = make_model("ridge", {"alpha": ALPHA})
        with threadpool_limits(limits=2):
            model.fit(train[FEATURES], train.target)
            replay = float(model.predict(forecast[FEATURES])[0])
        if not np.isclose(replay, row.ridge_station_raw, rtol=1e-10, atol=1e-12):
            raise ValueError("Local estimator refit differs from the saved prediction")
        imputer, scaler, ridge = (estimator for _, estimator in model.steps)
        transformed = scaler.transform(imputer.transform(forecast[FEATURES]))[0]
        terms = transformed * ridge.coef_
        if not np.isclose(float(ridge.intercept_) + terms.sum(), replay, rtol=1e-10, atol=1e-12):
            raise ValueError("Linear term decomposition does not reconstruct the prediction")
        ranges = {
            name: {
                "fitting_min": float(train[name].min()),
                "fitting_max": float(train[name].max()),
                "forecast_value": float(forecast[name].iloc[0]),
                "centered_linear_term_mg_l": float(terms[index]),
            }
            for index, name in enumerate(FEATURES)
        }
        cases.append(
            {
                "station": row.station,
                "date": row.date.date().isoformat(),
                "fitting_rows": len(train),
                "target": row.target,
                "ridge_station": row.ridge_station,
                "ridge_pooled": row.ridge_pooled,
                "seasonal_median": row.seasonal_median,
                "raw_prediction_replayed": replay,
                "ridge_intercept": float(ridge.intercept_),
                "feature_ranges_and_terms": ranges,
                "outside_fitting_range": [
                    name
                    for name, values in ranges.items()
                    if not values["fitting_min"]
                    <= values["forecast_value"]
                    <= values["fitting_max"]
                ],
                "independently_reconstructed_history": [
                    {"date": key_[1].isoformat(), "chloride_mg_l": independent[key_]}
                    for key_ in history_keys
                ],
                "share_of_2020_squared_error": float(
                    row.squared_error / cohort.squared_error.sum()
                ),
                "share_of_all_years_squared_error": float(row.squared_error / loss.sum()),
            }
        )
    return {
        "status": "post-inspection diagnostic; original forecasts and settings unchanged",
        "selection": "Three largest local-Ridge squared errors in 2020; ties by station then date",
        "forecast_year": 2020,
        "forecast_rows": len(cohort),
        "cases": cases,
        "provenance": {
            **code_provenance(),
            "prediction_sha256": sha256_file(prediction_path),
            "summary_sha256": sha256_file(summary_path),
            "source_manifest_sha256": sha256_file(Path("docs/receipts/source-manifest.json")),
            "audit_source_sha256": sha256_file(Path(__file__)),
        },
        "limits": "Selected difficult cases, not representative performance. Independent CSV agreement does not verify laboratory accuracy. Centered linear terms depend on scaling and correlated predictors; they do not establish physical or causal importance. No rows removed or parameters retuned.",
    }


if __name__ == "__main__":
    result = audit()
    reference = Path("docs/receipts/station-model-error-audit.json")
    expected = json.loads(reference.read_text())
    differences = compare_values(
        {k: v for k, v in result.items() if k != "provenance"},
        {k: v for k, v in expected.items() if k != "provenance"},
    )
    if differences:
        raise ValueError(f"Station-model diagnostic differs from reference: {differences}")
    output = OUT / "error-audit.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(f"Replayed and traced {len(result['cases'])} selected 2020 errors: {output}")
