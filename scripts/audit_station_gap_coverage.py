"""Describe every saved station-model forecast relative to its fitting gap range."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from chloride.console import print_scores
from chloride.download import sha256_file
from chloride.experiment import validate_predictions
from chloride.provenance import code_provenance
from chloride.station_models import MODELS, OUT, cohorts, load_visits
from chloride.verify import compare_values
from chloride.verify_station_models import verify_predictions

GROUPS = ("below", "within", "above")


def classify_gaps(fitting, forecast):
    """Use only this fold's station fitting histories; boundary values are within."""
    if fitting.empty or forecast.empty or fitting.date.max() >= forecast.date.min():
        raise ValueError("Fitting history must strictly precede a nonempty forecast cohort")
    for frame in (fitting, forecast):
        if not np.isfinite(frame.days_since).all() or frame.days_since.lt(0).any():
            raise ValueError("Elapsed days must be finite and nonnegative")
    bounds = fitting.groupby("station").days_since.agg(fitting_gap_min="min", fitting_gap_max="max")
    result = forecast.merge(bounds, on="station", how="left", validate="many_to_one")
    if result[["fitting_gap_min", "fitting_gap_max"]].isna().any().any():
        raise ValueError("Every forecast station must have a fitting gap range")
    result["gap_group"] = np.select(
        [
            result.days_since.lt(result.fitting_gap_min),
            result.days_since.gt(result.fitting_gap_max),
        ],
        ["below", "above"],
        default="within",
    )
    return result


def summarize_groups(frame):
    """Keep empty error estimates undefined and reconcile partition error totals."""
    validate_predictions(frame, list(MODELS))
    if not frame.gap_group.isin(GROUPS).all():
        raise ValueError("Unknown sampling-gap group")
    total_absolute = {name: float((frame[name] - frame.target).abs().sum()) for name in MODELS}
    total_squared = {name: float(((frame[name] - frame.target) ** 2).sum()) for name in MODELS}
    groups = []
    for label in GROUPS:
        subset = frame.loc[frame.gap_group.eq(label)]
        metrics = {}
        for name in MODELS:
            error = subset[name] - subset.target
            absolute, squared = float(error.abs().sum()), float((error**2).sum())
            metrics[name] = {
                "mae": absolute / len(subset) if len(subset) else None,
                "rmse": float(np.sqrt(squared / len(subset))) if len(subset) else None,
                "absolute_error_sum": absolute,
                "squared_error_sum": squared,
                "absolute_error_share": absolute / total_absolute[name]
                if total_absolute[name]
                else None,
                "squared_error_share": squared / total_squared[name]
                if total_squared[name]
                else None,
            }
        groups.append(
            {
                "gap_group": label,
                "rows": len(subset),
                "stations": subset.station.nunique(),
                "metrics": metrics,
            }
        )
    if sum(group["rows"] for group in groups) != len(frame):
        raise ValueError("Gap partition lost forecast rows")
    for name in MODELS:
        for field, total in [
            ("absolute_error_sum", total_absolute[name]),
            ("squared_error_sum", total_squared[name]),
        ]:
            if not np.isclose(
                sum(g["metrics"][name][field] for g in groups), total, rtol=1e-12, atol=1e-12
            ):
                raise ValueError("Partition error sums do not reconcile")
    return {"rows": len(frame), "stations": frame.station.nunique(), "groups": groups}


def print_summary(result):
    """Present the partition without confusing empty groups with zero error."""
    pooled = result["pooled"]
    print(f"\nSampling-gap diagnostic: {pooled['rows']:,} forecasts; predictions unchanged")
    labels = {
        "below": "Below fitting minimum",
        "within": "Within fitting range",
        "above": "Above fitting maximum",
    }
    for group in pooled["groups"]:
        title = f"{labels[group['gap_group']]}: {group['rows']:,} visits at {group['stations']:,} stations"
        if group["rows"]:
            print_scores(title, group["metrics"])
        else:
            print(f"\n{title}; errors not estimated")
        share = group["metrics"]["ridge_station"]["squared_error_share"]
        share_text = f"{share:.2%}" if share is not None else "undefined (zero total squared error)"
        print(f"Share of local Ridge squared error: {share_text}")
    print("Groups differ in stations and years; these are descriptive associations.")
    print(
        f"Annual detail and row-level membership: {OUT / 'gap-coverage.json'}, {OUT / 'gap-coverage.csv'}",
        flush=True,
    )


def main():
    summary_path, prediction_path = OUT / "summary.json", OUT / "predictions.csv"
    summary = json.loads(summary_path.read_text())
    if sha256_file(prediction_path) != summary["provenance"]["prediction_sha256"]:
        raise ValueError("Station-model prediction checksum mismatch")
    expected = json.loads(Path("docs/receipts/station-model-summary.json").read_text())
    differences = compare_values(
        {k: v for k, v in summary.items() if k != "provenance"},
        {k: v for k, v in expected.items() if k != "provenance"},
    )
    if differences:
        raise ValueError(f"Station-model reference differs: {differences}")
    predictions = pd.read_csv(prediction_path, dtype={"station": str}, parse_dates=["date"])
    visits = load_visits()
    verify_predictions(summary, predictions, visits)
    classified = []
    for year in range(2016, 2021):
        fitting, _, _ = cohorts(visits, year)
        classified.append(classify_gaps(fitting, predictions.loc[predictions.year.eq(year)]))
    rows = pd.concat(classified, ignore_index=True).sort_values(["year", "station", "date"])
    original = predictions.sort_values(["year", "station", "date"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(rows[original.columns].reset_index(drop=True), original)
    output = OUT / "gap-coverage.csv"
    rows.to_csv(output, index=False)
    result = {
        "status": "post-inspection descriptive gap diagnostic; predictions unchanged",
        "pooled": summarize_groups(rows),
        "folds": [
            {"forecast_year": year, **summarize_groups(rows.loc[rows.year.eq(year)])}
            for year in range(2016, 2021)
        ],
        "provenance": {
            **code_provenance(),
            "prediction_sha256": sha256_file(prediction_path),
            "summary_sha256": sha256_file(summary_path),
            "rows_sha256": sha256_file(output),
            "protocol_sha256": sha256_file(Path("docs/station-gap-protocol.md")),
            "script_sha256": sha256_file(Path(__file__)),
        },
        "limits": "Groups differ in stations and years; error differences are not causal gap effects. Univariate fitting ranges do not describe joint novelty or explain sampling interruptions. No retuning, refitting or row deletion.",
    }
    reference = json.loads(Path("docs/receipts/station-gap-coverage.json").read_text())
    differences = compare_values(
        {k: v for k, v in result.items() if k != "provenance"},
        {k: v for k, v in reference.items() if k != "provenance"},
    )
    if differences:
        raise ValueError(f"Gap diagnostic differs from the frozen reference: {differences}")
    (OUT / "gap-coverage.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print_summary(result)


if __name__ == "__main__":
    main()
