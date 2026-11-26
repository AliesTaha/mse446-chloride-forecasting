"""Exploratory sensitivity to geographic-block resampling; not a new primary test."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from chloride.download import sha256_file
from chloride.experiment import validate_predictions
from chloride.provenance import code_provenance
from chloride.verify import compare_values, verify_artifacts


def spatial_interval(frame, width, latitude_origin, longitude_origin):
    validate_predictions(frame, ["seasonal_median", "boosting"])
    coordinates = frame[["latitude", "longitude"]].to_numpy(dtype=float)
    if not np.isfinite(coordinates).all():
        raise ValueError("Every station requires finite coordinates; no stations may be dropped")
    stations = frame[["station", "latitude", "longitude"]].drop_duplicates()
    if stations.station.duplicated().any():
        raise ValueError("Each station must have one coordinate pair")
    if not np.isfinite(width) or width <= 0:
        raise ValueError("Cell width must be positive and finite")
    cells = frame.assign(
        latitude_cell=np.floor((frame.latitude - latitude_origin) / width).astype(int),
        longitude_cell=np.floor((frame.longitude - longitude_origin) / width).astype(int),
        delta=(frame.seasonal_median - frame.target).abs() - (frame.boosting - frame.target).abs(),
    )
    grouped = cells.groupby(["latitude_cell", "longitude_cell"]).agg(
        error_sum=("delta", "sum"), visits=("delta", "size"), stations=("station", "nunique")
    )
    if len(grouped) < 2:
        raise ValueError("Spatial uncertainty requires at least two occupied cells")
    rng = np.random.default_rng(446)
    draws = rng.integers(0, len(grouped), size=(2000, len(grouped)))
    differences = grouped.error_sum.to_numpy()[draws].sum(axis=1) / grouped.visits.to_numpy()[
        draws
    ].sum(axis=1)
    low, high = np.quantile(differences, [0.025, 0.975])
    return {
        "cell_width_degrees": width,
        "latitude_origin_degrees": latitude_origin,
        "longitude_origin_degrees": longitude_origin,
        "visits": len(frame),
        "stations": len(stations),
        "occupied_cells": len(grouped),
        "stations_per_cell": {
            "min": int(grouped.stations.min()),
            "median": float(grouped.stations.median()),
            "max": int(grouped.stations.max()),
        },
        "difference_median_minus_boosting": float(cells.delta.mean()),
        "ci95_low": float(low),
        "ci95_high": float(high),
        "bootstrap_replicates": 2000,
        "seed": 446,
    }


def main():
    root = Path("results")
    evaluation = json.loads((root / "evaluation.json").read_text())
    verify_artifacts(root, evaluation)
    pred = pd.read_csv(
        root / "predictions_primary.csv", dtype={"station": str}, parse_dates=["date"]
    )
    features = pd.read_parquet(root / "features_primary.parquet")
    locations = features.loc[
        features.year.between(2023, 2025), ["station", "date", "latitude", "longitude"]
    ]
    joined = pred.merge(
        locations, on=["station", "date"], how="outer", validate="one_to_one", indicator=True
    )
    if not joined["_merge"].eq("both").all():
        raise ValueError("Every primary prediction and test feature must match exactly")
    partitions = [
        spatial_interval(joined, width, lat, lon)
        for width in [1.0, 2.0]
        for lat in [0.0, width / 2]
        for lon in [0.0, width / 2]
    ]
    receipt = {
        "status": "exploratory geographic-block uncertainty sensitivity",
        "original_station_interval": evaluation["primary"]["paired_station_intervals"][
            "seasonal_median"
        ],
        "partitions": partitions,
        "provenance": {
            **code_provenance(),
            "prediction_sha256": sha256_file(root / "predictions_primary.csv"),
            "features_sha256": sha256_file(root / "features_primary.parquet"),
            "code_sha256": sha256_file(Path(__file__)),
            "protocol_sha256": sha256_file(Path("docs/exploratory-protocol.md")),
        },
        "limits": "Post-inspection exploratory sensitivity. Angular cells are not equal-area or hydrological regions. Grouping does not establish a physical correlation range, independence between cells or complete spatial uncertainty coverage. Original primary result retained.",
    }
    expected = json.loads(Path("docs/receipts/spatial-uncertainty.json").read_text())
    expected.pop("provenance", None)
    scientific = {key: value for key, value in receipt.items() if key != "provenance"}
    differences = compare_values(scientific, expected, "spatial_uncertainty")
    if differences:
        raise ValueError("Spatial sensitivity differs: " + "; ".join(differences))
    (root / "exploratory").mkdir(parents=True, exist_ok=True)
    (root / "exploratory/spatial-uncertainty.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
