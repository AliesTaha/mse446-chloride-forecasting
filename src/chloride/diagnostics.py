"""Descriptive error diagnostics on the already-inspected original test cohort."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

MODELS = ("persistence", "seasonal_median", "ridge", "boosting")


def error_groups(predictions: pd.DataFrame, group: str) -> pd.DataFrame:
    """Keep cohort sizes and tail errors beside means for each observed group."""
    rows = []
    for key, frame in predictions.groupby(group, observed=True):
        for model in MODELS:
            errors = np.abs(frame[model].to_numpy() - frame.target.to_numpy())
            rows.append(
                {
                    group: key,
                    "model": model,
                    "visits": len(frame),
                    "stations": frame.station.nunique(),
                    "mae": float(errors.mean()),
                    "median_absolute_error": float(np.median(errors)),
                    "p90_absolute_error": float(np.quantile(errors, 0.9)),
                    "p99_absolute_error": float(np.quantile(errors, 0.99)),
                    "rmse": float(np.sqrt(np.mean(errors**2))),
                }
            )
    return pd.DataFrame(rows)


def select_trace_stations(training: pd.DataFrame, count: int = 4) -> list[str]:
    """Choose the most observed training stations; tie-break by ID, never test errors."""
    coverage = training.groupby("station").size().rename("training_visits").reset_index()
    return (
        coverage.sort_values(["training_visits", "station"], ascending=[False, True])
        .head(count)
        .station.tolist()
    )


def run():
    output = Path("results/exploratory")
    output.mkdir(parents=True, exist_ok=True)
    pred = pd.read_csv(
        "results/predictions_primary.csv", dtype={"station": str}, parse_dates=["date"]
    )
    features = pd.read_parquet("results/features_primary.parquet")
    test_features = features.loc[
        features.year.between(2023, 2025),
        ["station", "date", "days_since", "latitude", "longitude"],
    ]
    joined = pred.merge(
        test_features, on=["station", "date"], validate="one_to_one", how="left", indicator=True
    )
    if not joined["_merge"].eq("both").all():
        raise ValueError("Every prediction must join to its forecast features")
    joined["gap_days"] = pd.cut(
        joined.days_since,
        [0, 30, 60, 90, 180, np.inf],
        labels=["1-30", "31-60", "61-90", "91-180", "181+"],
    )
    joined["month"] = joined.date.dt.month
    for group in ["station", "year", "season", "month", "gap_days"]:
        error_groups(joined, group).to_csv(output / f"errors_by_{group}.csv", index=False)
    station_errors = error_groups(joined, "station").pivot(
        index="station", columns="model", values="mae"
    )
    difference = station_errors.boosting - station_errors.seasonal_median
    loss = (joined.boosting - joined.target).abs()
    # Tail share describes where observed error accumulates; no outliers are removed.
    count = max(1, int(np.ceil(0.01 * len(joined))))
    selected = select_trace_stations(features.loc[features.year.le(2020)])
    joined.loc[joined.station.isin(selected)].drop(columns="_merge").to_csv(
        output / "training_selected_station_traces.csv", index=False
    )
    receipt = {
        "status": "descriptive diagnostics after original test inspection",
        "rows": len(joined),
        "stations": joined.station.nunique(),
        "stations_boosting_lower_mae_than_median": int(difference.lt(0).sum()),
        "stations_median_lower_mae_than_boosting": int(difference.gt(0).sum()),
        "stations_tied": int(difference.eq(0).sum()),
        "top_one_percent_visits": count,
        "share_of_boosting_absolute_error_in_top_one_percent": float(
            loss.nlargest(count).sum() / loss.sum()
        ),
        "selected_trace_stations": selected,
        "trace_selection": "Largest 2010-2020 eligible-feature counts; lexicographic ID tie-break",
        "observed_concentration_quantiles": {
            str(q): float(joined.target.quantile(q)) for q in [0, 0.25, 0.5, 0.75, 0.9, 0.99, 1.0]
        },
    }
    (output / "diagnostics-summary.json").write_text(json.dumps(receipt, indent=2, allow_nan=False))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    run()
