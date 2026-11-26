"""Describe changing coverage without attributing sampling gaps to a cause."""

import json
from pathlib import Path

import pandas as pd

from chloride.download import sha256_file
from chloride.provenance import code_provenance
from chloride.verify import compare_values


def summarize(frame):
    rows = []
    for year, group in frame.groupby("year"):
        counts = group.season.value_counts()
        rows.append(
            {
                "year": int(year),
                "visits": len(group),
                "stations": group.station.nunique(),
                "season_visits": {
                    season: int(counts.get(season, 0)) for season in ["DJF", "MAM", "JJA", "SON"]
                },
                "winter_fraction": float(group.season.eq("DJF").mean()),
            }
        )
    return rows


def main():
    features = Path("results/features_primary.parquet")
    earlier = Path("results/exploratory/earlier-year-predictions.csv")
    frozen = json.loads(Path("docs/receipts/frozen-config.json").read_text())
    backtest = json.loads(Path("results/exploratory/earlier-year-summary.json").read_text())
    hashes = {str(features): sha256_file(features), str(earlier): sha256_file(earlier)}
    if hashes[str(features)] != frozen["primary_feature_sha256"]:
        raise ValueError("Coverage input differs from frozen primary features")
    if hashes[str(earlier)] != backtest["provenance"]["artifact_sha256"][earlier.name]:
        raise ValueError("Coverage input differs from backtest prediction receipt")
    receipt = {
        "status": "descriptive observed-visit coverage",
        "primary_feature_cohort": summarize(pd.read_parquet(features)),
        "earlier_backtest_cohort": summarize(pd.read_csv(earlier, dtype={"station": str})),
        "provenance": {
            **code_provenance(),
            "input_sha256": hashes,
            "code_sha256": sha256_file(Path(__file__)),
        },
        "limits": "Counts describe retained feature-eligible observations, not all scheduled sampling or continuous water conditions. Each backtest uses its own fitting-period eligibility; primary eligibility uses 2010-2020. Coverage cannot establish why sampling changed or causally explain model errors.",
    }
    reference = json.loads(Path("docs/receipts/sampling-coverage.json").read_text())
    reference.pop("provenance", None)
    scientific = {key: value for key, value in receipt.items() if key != "provenance"}
    differences = compare_values(scientific, reference, "sampling_coverage")
    if differences:
        raise ValueError("Sampling coverage differs from reference: " + "; ".join(differences))
    output = Path("results/exploratory/sampling-coverage.json")
    output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
