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
