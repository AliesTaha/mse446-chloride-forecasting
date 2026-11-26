"""Measure simulation variation of the frozen station interval, not new evidence."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from chloride.download import sha256_file
from chloride.experiment import validate_predictions
from chloride.provenance import code_provenance
from chloride.verify import compare_values, verify_artifacts


def interval(grouped, seed, replicates):
    """Bound draw-matrix memory while preserving the generator's draw sequence."""
    rng = np.random.default_rng(seed)
    sums = grouped["sum"].to_numpy()
    counts = grouped["count"].to_numpy()
    values = np.empty(replicates)
    for start in range(0, replicates, 1000):
        end = min(start + 1000, replicates)
        draws = rng.integers(0, len(grouped), size=(end - start, len(grouped)))
        values[start:end] = sums[draws].sum(axis=1) / counts[draws].sum(axis=1)
    low, high = np.quantile(values, [0.025, 0.975])
    return {
        "seed": seed,
        "replicates": replicates,
        "ci95_low": float(low),
        "ci95_high": float(high),
    }


def main():
    root = Path("results")
    protocol_path = Path("docs/receipts/bootstrap-mc-protocol.json")
    protocol = json.loads(protocol_path.read_text())
    evaluation = json.loads((root / "evaluation.json").read_text())
    verify_artifacts(root, evaluation)
    pred = pd.read_csv(root / "predictions_primary.csv", dtype={"station": str})
    validate_predictions(pred, ["seasonal_median", "boosting"])
    delta = (pred.seasonal_median - pred.target).abs() - (pred.boosting - pred.target).abs()
    grouped = delta.groupby(pred.station).agg(["sum", "count"])
    short = [
        interval(grouped, seed, protocol["short_runs"]["replicates_each"])
        for seed in protocol["short_runs"]["seeds"]
    ]
    original = evaluation["primary"]["paired_station_intervals"]["seasonal_median"]
    differences = compare_values(
        short[0],
        {key: original[key] for key in ["ci95_low", "ci95_high"]},
        "original interval",
    )
    if differences:
        raise ValueError("Original interval did not reproduce: " + str(differences))
    long = interval(grouped, **protocol["long_run"])
    summary = {
        "status": "post-inspection Monte Carlo stability audit",
        "visits": len(pred),
        "stations": len(grouped),
        "point_difference": float(delta.mean()),
        "short_runs": short,
        "long_run": long,
        "endpoint_ranges_across_short_runs": {
            key: {"min": min(run[key] for run in short), "max": max(run[key] for run in short)}
            for key in ["ci95_low", "ci95_high"]
        },
        "long_minus_original_endpoints": {
            key: long[key] - original[key] for key in ["ci95_low", "ci95_high"]
        },
        "provenance": {
            **code_provenance(),
            "protocol_sha256": sha256_file(protocol_path),
            "predictions_sha256": sha256_file(root / "predictions_primary.csv"),
            "script_sha256": sha256_file(Path(__file__)),
        },
        "limitations": protocol["limitations"],
    }
    output = root / "bootstrap-monte-carlo.json"
    output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(f"{'Seed':>6} {'Replicates':>12} {'Lower':>12} {'Upper':>12}")
    for run in short + [long]:
        print(
            f"{run['seed']:>6} {run['replicates']:>12,} {run['ci95_low']:>12.6f} {run['ci95_high']:>12.6f}"
        )
    print(f"Full numerical audit: {output}")


if __name__ == "__main__":
    main()
