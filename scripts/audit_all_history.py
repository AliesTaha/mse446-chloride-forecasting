"""Independently reconstruct every primary target and history-derived feature.

Standard-library parsing follows the documented primary exclusion and duplicate
rules. The production adapter/cleaner is used only to supply the comparison, not
inside the independent reconstruction. This checks transformation consistency,
not the truth of laboratory measurements or historical publication availability.
"""

import bisect
import csv
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from chloride.data import clean_records, read_records
from chloride.download import sha256_file
from chloride.provenance import code_provenance

SOURCES = (
    "PWQMN_2010_2018a.csv",
    "PWQMN_2019-2021Marn.csv",
    "PWQMN_March22_2021-2024.csv",
    "PWQMN_2025.csv",
)


def independent_visits(root, filenames=SOURCES):
    candidates = defaultdict(list)
    chloride_rows = 0
    rejected_rows = 0
    for filename in filenames:
        with (root / filename).open(encoding="cp1252", newline="") as stream:
            reader = csv.DictReader(stream)
            legacy = "PARM" in reader.fieldnames
            for row in reader:
                analyte = row["PARM"] if legacy else row["Analyte"].strip().casefold()
                if analyte != ("CLIDUR" if legacy else "chloride"):
                    continue
                chloride_rows += 1
                unit = row["UNITS" if legacy else "Units"]
                if unit not in {"mg/L", "MILLIGRAM PER LITER"}:
                    raise ValueError(f"Unexpected unit in {filename}: {unit}")
                flags = [
                    row[key].replace(" ", "")
                    for key in (
                        ["REMARK_CODE_1", "REMARK_CODE_2", "VALUQUALIFI"]
                        if legacy
                        else ["Value Qualifier", "Remark Code"]
                    )
                ]
                # Primary analysis excludes all censor flags and every quality
                # category except blank or repeat-verified, in either schema.
                if any(flag not in {"", "RRV"} for flag in flags) or (
                    not legacy and row["Result Call"] not in {"", "Detected"}
                ):
                    rejected_rows += 1
                    continue
                try:
                    day = date.fromisoformat(row["DATE_YYYYMMDD" if legacy else "Collection Date"])
                    value = float(row["RESULT" if legacy else "Result"])
                except ValueError:
                    rejected_rows += 1
                    continue
                if not 2010 <= day.year <= 2025 or not math.isfinite(value) or value < 0:
                    rejected_rows += 1
                    continue
                raw_id = row["STATION" if legacy else "Collection Site"].strip().lstrip("'")
                station = raw_id.zfill(11) if raw_id.isdigit() else "site-label:" + raw_id
                candidates[(station, day)].append(("RRV" in flags, value))
    visits = {}
    for key, rows in candidates.items():
        best = max(verified for verified, _ in rows)
        visits[key] = statistics.median(value for verified, value in rows if verified == best)
    return visits, {"source_chloride_rows": chloride_rows, "excluded_rows": rejected_rows}


def reconcile_history(visits, features):
    by_station = defaultdict(list)
    for (station, day), value in visits.items():
        by_station[station].append((day, value))
    histories = {}
    for station, rows in by_station.items():
        rows.sort()
        histories[station] = ([day for day, _ in rows], [value for _, value in rows])
    for row in features.itertuples():
        day = row.date.date()
        dates, values = histories[row.station]
        index = bisect.bisect_left(dates, day)
        if index < 3:
            raise ValueError(f"Insufficient independent history: {row.station}/{day}")
        lag = values[index - 3 : index][::-1]
        expected = {
            "target": visits[(row.station, day)],
            "lag1": lag[0],
            "lag2": lag[1],
            "lag3": lag[2],
            "lag_mean": statistics.mean(lag),
            "lag_std": statistics.stdev(lag),
            "days_since": (day - dates[index - 1]).days,
        }
        for name, value in expected.items():
            if not math.isclose(getattr(row, name), value, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError(f"Independent {name} mismatch: {row.station}/{day}")
        if row.history_date.date() != dates[index - 1]:
            raise ValueError(f"Independent history_date mismatch: {row.station}/{day}")
    return len(features)


def main():
    root = Path("data/raw")
    reference = Path("docs/receipts/source-manifest.json")
    manifest = json.loads(reference.read_text())
    hashes = {item["filename"]: item["sha256"] for item in manifest["resources"]}
    for filename in SOURCES:
        if sha256_file(root / filename) != hashes[filename]:
            raise ValueError(f"Raw source differs from frozen snapshot: {filename}")
    visits, counts = independent_visits(root)
    coords = pd.read_csv(root / "PWQMN-Stations.csv", dtype=str, encoding="utf-8-sig")
    production, _ = clean_records(read_records(root), coords)
    actual = {(r.station, r.date.date()): r.target for r in production.itertuples()}
    if actual.keys() != visits.keys() or any(
        not math.isclose(actual[k], v, rel_tol=0, abs_tol=1e-12) for k, v in visits.items()
    ):
        raise ValueError("Independently reconstructed primary visit cohort/targets differ")
    features_path = Path("results/features_primary.parquet")
    frozen = json.loads(Path("docs/receipts/frozen-config.json").read_text())
    if sha256_file(features_path) != frozen["primary_feature_sha256"]:
        raise ValueError("Primary feature snapshot differs from frozen study")
    rows = reconcile_history(visits, pd.read_parquet(features_path))
    receipt = {
        "status": "passed",
        **counts,
        "visits_reconciled": len(visits),
        "feature_rows_reconciled": rows,
        "checked_fields": [
            "target",
            "lag1",
            "lag2",
            "lag3",
            "lag_mean",
            "lag_std",
            "days_since",
            "history_date",
        ],
        "provenance": {
            **code_provenance(),
            "source_sha256": {name: hashes[name] for name in SOURCES},
            "feature_sha256": sha256_file(features_path),
            "audit_code_sha256": sha256_file(Path(__file__)),
        },
        "limits": "Primary measured visits and history-derived fields only. Coordinates/calendar encodings and sensitivity scenarios are not independently reconstructed here. Source measurement accuracy and historical release timing remain unverified.",
    }
    output = Path("results/exploratory/all-history-audit.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
