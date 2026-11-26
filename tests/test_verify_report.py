"""A stale or mismatched report must not pass the handoff check."""

import importlib.util
import json
from pathlib import Path

import pytest

from chloride.download import sha256_file

spec = importlib.util.spec_from_file_location(
    "verify_report", Path(__file__).resolve().parents[1] / "scripts/verify_report.py"
)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.mark.parametrize("change", [None, "pdf", "builder"])
def test_report_binding(tmp_path, change):
    pdf = tmp_path / "report.pdf"
    pdf.write_bytes(b"%PDF-test-fixture")
    builder = tmp_path / "report.py"
    builder.write_text("# fixture builder\n")
    receipt = tmp_path / "receipt.json"
    receipt.write_text(
        json.dumps(
            {
                "output_sha256": {"technical-report.pdf": sha256_file(pdf)},
                "builder_sha256": sha256_file(builder),
                "inputs": [],
            }
        )
    )
    if change is None:
        assert checker.verify(pdf, receipt, builder)["status"] == "passed"
    else:
        (pdf if change == "pdf" else builder).write_text("changed")
        with pytest.raises(ValueError, match="differs"):
            checker.verify(pdf, receipt, builder)


@pytest.mark.parametrize("change", [None, "modified", "missing", "traversal"])
def test_committed_inputs_are_checked_but_generated_inputs_are_not_required(tmp_path, change):
    pdf = tmp_path / "report.pdf"
    pdf.write_bytes(b"pdf")
    builder = tmp_path / "report.py"
    builder.write_text("builder")
    source = tmp_path / "docs/receipts/extension.json"
    source.parent.mkdir(parents=True)
    source.write_text('{"mae": 10}')
    record = {
        "output_sha256": {"technical-report.pdf": sha256_file(pdf)},
        "builder_sha256": sha256_file(builder),
        "inputs": [
            {"path": "docs/receipts/extension.json", "sha256": sha256_file(source)},
            {"path": "results/evaluation.json", "sha256": "recorded-original-generated-hash"},
        ],
    }
    if change == "modified":
        source.write_text('{"mae": 999}')
    elif change == "missing":
        source.unlink()
    elif change == "traversal":
        record["inputs"][0]["path"] = "docs/receipts/../../elsewhere"
    receipt = tmp_path / "receipt.json"
    receipt.write_text(json.dumps(record))
    if change is None:
        result = checker.verify(pdf, receipt, builder, root=tmp_path)
        assert result["committed_inputs_verified"] == ["docs/receipts/extension.json"]
        assert result["numeric_inputs_recorded"] == 2
    else:
        with pytest.raises(ValueError, match="input"):
            checker.verify(pdf, receipt, builder, root=tmp_path)
