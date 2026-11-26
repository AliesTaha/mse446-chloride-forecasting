"""Reconstruct the primary median baseline without its pandas groupby implementation."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import pandas as pd

from chloride.download import sha256_file
from chloride.provenance import code_provenance
from chloride.verify import verify

# Spell out the meteorological seasons independently of the feature-builder formula.
SEASONS = {
    1: "DJF",
    2: "DJF",
    3: "MAM",
    4: "MAM",
    5: "MAM",
    6: "JJA",
    7: "JJA",
    8: "JJA",
    9: "SON",
    10: "SON",
    11: "SON",
    12: "DJF",
}


def main():
    root = Path("results")
    verify(root, Path("docs/receipts"))
    feature_path, prediction_path = (
        root / "features_primary.parquet",
        root / "predictions_primary.csv",
    )
    features = pd.read_parquet(feature_path)
    predictions = pd.read_csv(prediction_path, dtype={"station": str}, parse_dates=["date"])
    station_values, seasonal_values = defaultdict(list), defaultdict(list)
    for row in features.itertuples():
        season = SEASONS[row.date.month]
        if row.season != season:
            raise ValueError("Feature season differs from independent calendar mapping")
        if row.date.year <= 2022:
            station_values[row.station].append(row.target)
            seasonal_values[(row.station, season)].append(row.target)
    fallback, first_example = [], None
    maximum_difference = 0.0
    for row in predictions.sort_values(["station", "date"]).itertuples():
        season = SEASONS[row.date.month]
        if row.season != season:
            raise ValueError("Prediction season differs from independent calendar mapping")
        values = seasonal_values.get((row.station, season))
        if not values:
            values = station_values[row.station]
            if not values:
                raise ValueError("Forecast station has no fitting history")
            fallback.append(
                {"station": row.station, "date": row.date.date().isoformat(), "season": season}
            )
            if first_example is None:
                first_example = {
                    **fallback[-1],
                    "fitting_rows": len(values),
                    "sorted_fitting_targets": sorted(values),
                    "forecast": median(values),
                    "observed_target": row.target,
                }
        difference = abs(median(values) - row.seasonal_median)
        maximum_difference = max(maximum_difference, difference)
        if difference != 0:
            raise ValueError(f"Independent median differs at {row.station} {row.date}")
    result = {
        "status": "passed",
        "forecasts": len(predictions),
        "maximum_absolute_difference": maximum_difference,
        "fallback_visits": len(fallback),
        "fallback_stations": len({row["station"] for row in fallback}),
        "fallback_seasons": dict(sorted(Counter(row["season"] for row in fallback).items())),
        "fallback_keys": fallback,
        "first_fallback_by_station_date": first_example,
        "provenance": {
            **code_provenance(),
            "feature_sha256": sha256_file(feature_path),
            "prediction_sha256": sha256_file(prediction_path),
            "script_sha256": sha256_file(Path(__file__)),
        },
        "scope": "Exact replay of all primary median predictions with explicit month mapping and standard-library median, using hash-verified feature-eligible fitting rows through 2022. This checks baseline arithmetic and fallback usage, not independent raw-data reconstruction or prospective accuracy.",
    }
    output = root / "primary-baseline-audit.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(
        f"Exact median replay: {len(predictions):,} visits; {len(fallback)} station-median fallbacks. {output}"
    )


if __name__ == "__main__":
    main()
