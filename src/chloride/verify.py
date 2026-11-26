"""Verify a reproduced run against committed scientific receipts.

Environment and code provenance may differ on a replay. Scientific results must
match within a declared floating-point tolerance; missing fields are failures.
"""

import argparse
import json
import math
from pathlib import Path


def compare_values(actual, expected, path="result", *, rtol=1e-10, atol=1e-12):
    """Return actionable differences without treating booleans as numeric values."""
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
        elif not math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol):
            differences.append(f"{path}: expected {expected!r}, found {actual!r}")
    elif actual != expected:
        differences.append(f"{path}: expected {expected!r}, found {actual!r}")
    return differences


def verify(results: Path, reference: Path) -> dict:
    actual = json.loads((results / "evaluation.json").read_text())
    expected = json.loads((reference / "evaluation.json").read_text())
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
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--reference", type=Path, default=Path("docs/receipts"))
    args = parser.parse_args()
    receipt = verify(args.results, args.reference)
    (args.results / "verification.json").write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
