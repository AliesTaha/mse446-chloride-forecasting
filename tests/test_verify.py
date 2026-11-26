import json

import pytest

from chloride.verify import compare_values, verify


def test_comparison_tolerates_roundoff_but_detects_changed_claims():
    assert compare_values({"mae": 1.0 + 1e-12}, {"mae": 1.0}) == []
    assert compare_values({"mae": 1.1}, {"mae": 1.0})
    assert compare_values({"supported": 1}, {"supported": True})
    assert compare_values({"mae": float("nan")}, {"mae": 1.0})
    assert compare_values({}, {"mae": 1.0}) == ["result.mae: missing"]


def test_verifier_ignores_only_provenance_and_writes_no_false_success(tmp_path):
    results = tmp_path / "results"
    reference = tmp_path / "reference"
    results.mkdir()
    reference.mkdir()
    expected = {"primary": {"rows": 4, "mae": 2.0}, "provenance": {"git_commit": "old"}}
    actual = {"primary": {"rows": 4, "mae": 2.0}, "provenance": {"git_commit": "new"}}
    (reference / "evaluation.json").write_text(json.dumps(expected))
    (results / "evaluation.json").write_text(json.dumps(actual))
    assert verify(results, reference, check_artifacts=False)["status"] == "passed"
    actual["primary"]["rows"] = 3
    (results / "evaluation.json").write_text(json.dumps(actual))
    with pytest.raises(ValueError, match="primary.rows"):
        verify(results, reference, check_artifacts=False)


def test_strict_verification_rejects_a_summary_without_run_artifacts(tmp_path):
    results = tmp_path / "results"
    reference = tmp_path / "reference"
    results.mkdir()
    reference.mkdir()
    for folder in [results, reference]:
        (folder / "evaluation.json").write_text('{"primary": {"rows": 4}}')
    with pytest.raises(ValueError, match="Missing artifact hashes"):
        verify(results, reference)


@pytest.fixture
def serialized_run(tmp_path):
    import pandas as pd

    from chloride.download import sha256_file
    from chloride.experiment import summarize

    pred = pd.DataFrame(
        {
            "station": ["00000000001", "00000000001", "00000000002", "00000000002"],
            "date": ["2023-01-01", "2023-02-01", "2023-01-01", "2023-02-01"],
            "target": [10.0, 20.0, 140.0, 150.0],
            "persistence": [9.0, 10.0, 135.0, 140.0],
            "seasonal_median": [12.0, 12.0, 142.0, 142.0],
            "ridge": [11.0, 18.0, 130.0, 145.0],
            "boosting": [11.0, 19.0, 139.0, 149.0],
        }
    )
    metric = summarize(pred)
    names = ["frozen-config.json", "seasonal-errors.csv", "validation-importance.csv"]
    for scenario in ["primary", "lag30", "censor_half"]:
        filename = f"predictions_{scenario}.csv"
        pred.to_csv(tmp_path / filename, index=False)
        names.extend(
            [f"features_{scenario}.parquet"]
            + [f"{scenario}_{m}.joblib" for m in ["ridge", "boosting"]]
        )
    # These placeholders exercise hash binding only; no model files are unpickled.
    for name in names:
        (tmp_path / name).write_text("fixture")
    names.extend(f"predictions_{s}.csv" for s in ["primary", "lag30", "censor_half"])
    evaluation = {s: metric for s in ["primary", "lag30", "censor_half"]}
    evaluation.update(
        {
            f"{s}_common": {"primary": metric, "sensitivity": metric}
            for s in ["lag30", "censor_half"]
        }
    )
    evaluation["provenance"] = {"artifact_sha256": {n: sha256_file(tmp_path / n) for n in names}}
    return tmp_path, evaluation


def test_artifact_verifier_detects_changed_prediction_bytes(serialized_run):
    from chloride.verify import verify_artifacts

    root, evaluation = serialized_run
    assert verify_artifacts(root, evaluation)["hashed_files"] == 15
    with (root / "predictions_primary.csv").open("a") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="checksum mismatch: predictions_primary.csv"):
        verify_artifacts(root, evaluation)


def test_artifact_verifier_recomputes_claims_even_when_hash_is_updated(serialized_run):
    import pandas as pd

    from chloride.download import sha256_file
    from chloride.verify import verify_artifacts

    root, evaluation = serialized_run
    path = root / "predictions_primary.csv"
    pred = pd.read_csv(path, dtype={"station": str})
    pred.loc[0, "boosting"] = 40.0
    pred.to_csv(path, index=False)
    evaluation["provenance"]["artifact_sha256"][path.name] = sha256_file(path)
    with pytest.raises(ValueError, match="Predictions disagree with run summary"):
        verify_artifacts(root, evaluation)


@pytest.mark.parametrize("bad_date", ["2026-01-01", "2022-12-31", "not-a-date", ""])
def test_primary_verifier_rejects_invalid_holdout_dates_even_with_matching_metrics(
    serialized_run, bad_date
):
    import pandas as pd

    from chloride.download import sha256_file
    from chloride.verify import verify_artifacts

    root, evaluation = serialized_run
    # Alter every scenario identically so common-cohort joins and all numeric
    # summaries still match. Refreshed hashes alone must not legitimize the date.
    for scenario in ["primary", "lag30", "censor_half"]:
        path = root / f"predictions_{scenario}.csv"
        frame = pd.read_csv(path, dtype={"station": str})
        frame.loc[0, "date"] = bad_date
        frame.to_csv(path, index=False)
        evaluation["provenance"]["artifact_sha256"][path.name] = sha256_file(path)
    with pytest.raises(ValueError, match="2023-2025 holdout dates"):
        verify_artifacts(root, evaluation)


def test_primary_verifier_rejects_year_date_disagreement(serialized_run):
    import pandas as pd

    from chloride.download import sha256_file
    from chloride.verify import verify_artifacts

    root, evaluation = serialized_run
    path = root / "predictions_primary.csv"
    frame = pd.read_csv(path, dtype={"station": str})
    frame["year"] = 2024  # dates are in 2023; metrics cannot detect this discrepancy
    frame.to_csv(path, index=False)
    evaluation["provenance"]["artifact_sha256"][path.name] = sha256_file(path)
    with pytest.raises(ValueError, match="year disagrees with date"):
        verify_artifacts(root, evaluation)


def test_integer_reference_values_are_exact_even_for_large_counts():
    assert compare_values({"rows": 4.0}, {"rows": 4}) == []
    assert compare_values({"rows": 4.0 + 1e-12}, {"rows": 4})
    assert compare_values({"rows": 10_000_000_001}, {"rows": 10_000_000_000})
    # Scientific float metrics retain the original cross-platform tolerance.
    assert compare_values({"mae": 4.0 + 1e-12}, {"mae": 4.0}) == []


def test_partial_summary_comparison_still_requires_every_expected_field():
    assert compare_values({"rows": 4, "other": 9}, {"rows": 4}) == []
    assert compare_values({"other": 9}, {"rows": 4}) == ["result.rows: missing"]
