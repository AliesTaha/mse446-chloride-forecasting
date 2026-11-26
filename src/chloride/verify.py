"""Verify a reproduced run against committed scientific receipts.

Environment and code provenance may differ on a replay. Scientific results must
match within a declared floating-point tolerance; missing fields are failures.
"""

import argparse
import json
import math
from pathlib import Path

import pandas as pd

from chloride.download import sha256_file
from chloride.experiment import summarize


def compare_values(actual, expected, path="result", *, rtol=1e-10, atol=1e-12):
    """Compare expected fields: exact integers/booleans, tolerant finite floats.

    Extra object keys are allowed because callers also compare partial computed
    summaries. Every key in the expected object must exist in the actual object.
    """
    differences = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"{path}: expected an object"]
        for key, value in expected.items():
            if key not in actual:
                differences.append(f"{path}.{key}: missing")
            else:
                differences.extend(
                    compare_values(actual[key], value, f"{path}.{key}", rtol=rtol, atol=atol)
                )
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return [f"{path}: list length/type mismatch"]
        for index, value in enumerate(expected):
            differences.extend(
                compare_values(actual[index], value, f"{path}[{index}]", rtol=rtol, atol=atol)
            )
    elif isinstance(expected, bool) or expected is None:
        if actual is not expected:
            differences.append(f"{path}: expected {expected!r}, found {actual!r}")
    elif isinstance(expected, (int, float)):
        if (
            isinstance(actual, bool)
            or not isinstance(actual, (int, float))
            or not math.isfinite(actual)
        ):
            differences.append(f"{path}: expected finite numeric value, found {actual!r}")
        elif isinstance(expected, int):
            # Counts and integer settings do not incur floating-point roundoff.
            # An equal numeric representation (4.0 versus 4) is acceptable; a
            # fractional count or a one-row change in a large cohort is not.
            if actual != expected:
                differences.append(f"{path}: expected {expected!r}, found {actual!r}")
        elif not math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol):
            differences.append(f"{path}: expected {expected!r}, found {actual!r}")
    elif actual != expected:
        differences.append(f"{path}: expected {expected!r}, found {actual!r}")
    return differences


def verify_artifacts(results: Path, evaluation: dict) -> dict:
    """Detect changed files and reconcile serialized predictions with their claims."""
    hashes = evaluation.get("provenance", {}).get("artifact_sha256")
    if not isinstance(hashes, dict) or not hashes:
        raise ValueError("Missing artifact hashes; rerun evaluate or explicitly use --summary-only")
    required = {"frozen-config.json", "seasonal-errors.csv", "validation-importance.csv"}
    for scenario in ["primary", "lag30", "censor_half"]:
        required.update(
            {f"features_{scenario}.parquet", f"predictions_{scenario}.csv"}
            | {f"{scenario}_{model}.joblib" for model in ["ridge", "boosting"]}
        )
    missing = required.difference(hashes)
    if missing:
        raise ValueError(f"Artifact manifest is incomplete: {sorted(missing)}")
    for name, expected in hashes.items():
        if Path(name).name != name or name in {"", ".", ".."}:
            raise ValueError(f"Invalid artifact filename: {name!r}")
        path = results / name
        if not path.is_file():
            raise ValueError(f"Missing run artifact: {name}")
        if sha256_file(path) != expected:
            raise ValueError(f"Run artifact checksum mismatch: {name}")
    forecasts = {
        scenario: pd.read_csv(
            results / f"predictions_{scenario}.csv", dtype={"station": str, "date": str}
        )
        for scenario in ["primary", "lag30", "censor_half"]
    }
    for scenario, pred in forecasts.items():
        # Metrics alone cannot distinguish a correct holdout from the same numeric
        # rows mislabeled with training or future dates. Parse explicitly: read_csv
        # may leave an invalid date column as strings rather than raising an error.
        dates = pd.to_datetime(pred["date"], format="%Y-%m-%d", errors="coerce")
        if dates.isna().any() or not dates.between("2023-01-01", "2025-12-31").all():
            raise ValueError(f"{scenario}: predictions require valid 2023-2025 holdout dates")
        if "year" in pred and not pred["year"].eq(dates.dt.year).all():
            raise ValueError(f"{scenario}: recorded prediction year disagrees with date")
        pred["date"] = dates
    recomputed = {scenario: summarize(pred) for scenario, pred in forecasts.items()}
    for scenario in ["lag30", "censor_half"]:
        primary, other = forecasts["primary"], forecasts[scenario]
        keys = ["station", "date"]
        shared = primary[keys].merge(other[keys], on=keys, validate="one_to_one")
        recomputed[f"{scenario}_common"] = {
            "primary": summarize(primary.merge(shared, on=keys, validate="one_to_one")),
            "sensitivity": summarize(other.merge(shared, on=keys, validate="one_to_one")),
        }
    scientific = {key: value for key, value in evaluation.items() if key != "provenance"}
    differences = compare_values(recomputed, scientific, "saved_predictions")
    if differences:
        raise ValueError("Predictions disagree with run summary:\n" + "\n".join(differences))
    return {"hashed_files": len(hashes), "recomputed_scenarios": list(recomputed)}


def verify(results: Path, reference: Path, *, check_artifacts: bool = True) -> dict:
    actual = json.loads((results / "evaluation.json").read_text())
    expected = json.loads((reference / "evaluation.json").read_text())
    artifacts = verify_artifacts(results, actual) if check_artifacts else None
    # A rerun records its current code/environment, so compare scientific values separately.
    actual.pop("provenance", None)
    expected.pop("provenance", None)
    differences = compare_values(actual, expected)
    if differences:
        raise ValueError("Reproduction differs from reference:\n" + "\n".join(differences))
    return {
        "status": "passed",
        "reference": str(reference / "evaluation.json"),
        "scenarios": list(expected),
        "relative_tolerance": 1e-10,
        "absolute_tolerance": 1e-12,
        "scope": "All scientific fields in the committed evaluation receipt; provenance excluded",
        "artifact_verification": artifacts,
        "summary_only": not check_artifacts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--reference", type=Path, default=Path("docs/receipts"))
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Compare summary JSON only; does not establish artifact or prediction consistency",
    )
    args = parser.parse_args()
    receipt = verify(args.results, args.reference, check_artifacts=not args.summary_only)
    (args.results / "verification.json").write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
