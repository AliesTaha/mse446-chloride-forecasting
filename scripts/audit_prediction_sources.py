"""Independently reconcile held-out targets and trace the largest prediction errors.

Uses the standard-library CSV reader and the documented primary quality rules,
not the model's schema adapter or cleaning implementation. This is a provenance
check, not validation of the laboratory measurements or an outlier-removal rule.
"""

import csv
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from chloride.data import FEATURES
from chloride.download import sha256_file
from chloride.provenance import code_provenance
from chloride.verify import verify_artifacts

MODERN_SOURCES = ("PWQMN_March22_2021-2024.csv", "PWQMN_2025.csv")


def read_modern_visits(root: Path, filenames=MODERN_SOURCES):
    """Resolve valid modern chloride records by station/day using raw source values."""
    records = defaultdict(list)
    for filename in filenames:
        with (root / filename).open(encoding="cp1252", newline="") as stream:
            for ordinal, row in enumerate(csv.DictReader(stream), 1):
                if row["Analyte"].strip().casefold() != "chloride":
                    continue
                if row["Units"] not in {"mg/L", "MILLIGRAM PER LITER"}:
                    raise ValueError(f"Unexpected chloride units at {filename}:{ordinal}")
                flags = [row[key].replace(" ", "") for key in ["Value Qualifier", "Remark Code"]]
                if any(flag not in {"", "RRV"} for flag in flags):
                    continue
                if row["Result Call"] not in {"", "Detected"}:
                    continue
                try:
                    value = float(row["Result"])
                    visit_date = date.fromisoformat(row["Collection Date"])
                except ValueError:
                    continue
                if not math.isfinite(value) or value < 0:
                    continue
                raw_station = row["Collection Site"].strip().lstrip("'")
                station = (
                    raw_station.zfill(11) if raw_station.isdigit() else "site-label:" + raw_station
                )
                records[(station, visit_date)].append(
                    {
                        "source": filename,
                        "source_record": ordinal,
                        "reported_value": value,
                        "units": row["Units"],
                        "method": row["Method"],
                        "qualifiers": flags,
                        "verified_repeat": "RRV" in flags,
                    }
                )
    visits = {}
    for key, candidates in records.items():
        verified = any(row["verified_repeat"] for row in candidates)
        selected = [row for row in candidates if row["verified_repeat"] == verified]
        visits[key] = {
            "target": statistics.median(row["reported_value"] for row in selected),
            "selected_records": selected,
            "lower_priority_records": len(candidates) - len(selected),
        }
    return visits


def prior_history(visits, station, forecast_date):
    """Return the latest three strictly prior visits, newest first."""
    available = sorted(
        [key for key in visits if key[0] == station and key[1] < forecast_date],
        key=lambda key: key[1],
        reverse=True,
    )[:3]
    if len(available) != 3:
        raise ValueError("Modern-source window does not contain three prior visits for this trace")
    return [{"date": key[1].isoformat(), **visits[key]} for key in available]


def main():
    root = Path("results")
    evaluation = json.loads((root / "evaluation.json").read_text())
    verify_artifacts(root, evaluation)
    expected_sources = json.loads(Path("docs/receipts/source-manifest.json").read_text())
    # The manifest schema is checked by the normal download command; use the pinned
    # per-file hashes here to bind this independent audit to the same raw snapshot.
    source_hashes = {name: sha256_file(Path("data/raw") / name) for name in MODERN_SOURCES}
    pinned = {
        resource["filename"]: resource["sha256"] for resource in expected_sources["resources"]
    }
    for filename, digest in source_hashes.items():
        if digest != pinned.get(filename):
            raise ValueError(f"Raw source differs from the frozen snapshot: {filename}")
    visits = read_modern_visits(Path("data/raw"))
    pred = pd.read_csv(
        root / "predictions_primary.csv", dtype={"station": str}, parse_dates=["date"]
    )
    features = pd.read_parquet(root / "features_primary.parquet").set_index(["station", "date"])
    missing = []
    mismatches = []
    for row in pred.itertuples():
        key = (row.station, row.date.date())
        if key not in visits:
            missing.append([row.station, str(row.date.date())])
        elif not math.isclose(row.target, visits[key]["target"], rel_tol=0, abs_tol=1e-12):
            mismatches.append(
                [row.station, str(row.date.date()), row.target, visits[key]["target"]]
            )
    if missing or mismatches:
        raise ValueError(
            f"Raw target reconciliation failed: missing={missing}, mismatches={mismatches}"
        )
    ranked = pred.assign(absolute_error=(pred.boosting - pred.target).abs()).sort_values(
        ["absolute_error", "station", "date"], ascending=[False, True, True]
    )
    traces = []
    for row in ranked.head(12).itertuples():
        history = prior_history(visits, row.station, row.date.date())
        values = [entry["target"] for entry in history]
        actual_features = features.loc[(row.station, row.date)]
        expected = {
            **{f"lag{i + 1}": value for i, value in enumerate(values)},
            "lag_mean": statistics.mean(values),
            "lag_std": statistics.stdev(values),
            "days_since": (row.date.date() - date.fromisoformat(history[0]["date"])).days,
        }
        for name, value in expected.items():
            if not math.isclose(float(actual_features[name]), value, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError(f"Historical feature mismatch at {row.station}/{row.date}: {name}")
        traces.append(
            {
                "station": row.station,
                "date": str(row.date.date()),
                "target": row.target,
                "boosting": row.boosting,
                "seasonal_median": row.seasonal_median,
                "persistence": row.persistence,
                "absolute_error": row.absolute_error,
                "direction": "underprediction" if row.boosting < row.target else "overprediction",
                "source_target": visits[(row.station, row.date.date())],
                "prior_visits_newest_first": history,
                "features": {name: float(actual_features[name]) for name in FEATURES},
            }
        )
    receipt = {
        "status": "passed",
        "targets_reconciled": len(pred),
        "target_absolute_tolerance": 1e-12,
        "extreme_cases_traced": len(traces),
        "largest_twelve_share_of_absolute_error": float(
            ranked.absolute_error.head(12).sum() / ranked.absolute_error.sum()
        ),
        "largest_twelve_share_of_squared_error": float(
            (ranked.absolute_error.head(12) ** 2).sum() / (ranked.absolute_error**2).sum()
        ),
        "selection": "Twelve largest absolute boosting errors; station/date tie-break; descriptive after test inspection",
        "provenance": {
            **code_provenance(),
            "audit_code_sha256": sha256_file(Path(__file__)),
            "source_sha256": source_hashes,
            "source_manifest_sha256": sha256_file(Path("docs/receipts/source-manifest.json")),
            "predictions_sha256": sha256_file(root / "predictions_primary.csv"),
            "features_sha256": sha256_file(root / "features_primary.parquet"),
        },
        "cases": traces,
        "limits": "Confirms raw values, units, quality-rule aggregation and six historical features for traced cases. Does not establish laboratory accuracy, ecological effects, or real-time release availability. No observations removed and no models retuned.",
    }
    output = root / "exploratory/prediction-source-audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {key: receipt[key] for key in ["status", "targets_reconciled", "extreme_cases_traced"]}
        )
    )


if __name__ == "__main__":
    main()
