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
    assert verify(results, reference)["status"] == "passed"
    actual["primary"]["rows"] = 3
    (results / "evaluation.json").write_text(json.dumps(actual))
    with pytest.raises(ValueError, match="primary.rows"):
        verify(results, reference)
