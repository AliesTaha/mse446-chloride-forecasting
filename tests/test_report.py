"""Report smoke test and protection against stale hardcoded findings."""

import json
import shutil
from pathlib import Path

import pandas as pd

from chloride.report import build

RECEIPTS = Path(__file__).resolve().parents[1] / "docs" / "receipts"


def test_report_renders_and_reads_changed_metrics(tmp_path):
    for name in [
        "evaluation.json",
        "frozen-config.json",
        "data-audit.json",
        "seasonal-errors.csv",
        "validation-importance.csv",
    ]:
        shutil.copyfile(RECEIPTS / name, tmp_path / name)
    # Temporary test-only data. No generated test artifact is delivered as research.
    pd.DataFrame({"target": [1.0, 10.0], "boosting": [2.0, 9.0]}).to_csv(
        tmp_path / "predictions_primary.csv", index=False
    )
    path = tmp_path / "evaluation.json"
    result = json.loads(path.read_text())
    metrics = result["primary"]["metrics"]["boosting"]
    metrics.update(actual_exceedances=2000, true_positive=1500, false_positive=400)
    metrics.update(recall_above_120=0.75, precision_above_120=1500 / 1900)
    path.write_text(json.dumps(result))
    build(root=tmp_path, receipts=RECEIPTS)
    assert (tmp_path / "technical-report.pdf").read_bytes().startswith(b"%PDF-")
    sections = json.loads((tmp_path / "report-content.json").read_text())
    text = "\n".join(p for _, paragraphs in sections for p in paragraphs)
    assert "2,000 test exceedances" in text
    assert "detected 1,500" in text
    assert "raised 400 false alarms" in text
    assert "No separate classifier was trained" not in text
    assert "not a nested historical model-selection simulation" in text
    assert len([heading for heading, _ in sections if heading.startswith("Appendix")]) == 3
    sources = json.loads((tmp_path / "report-sources.json").read_text())
    assert len(sources["inputs"]) == 9
    assert all(len(source["sha256"]) == 64 for source in sources["inputs"])
    assert all(
        (tmp_path / "figures" / f"{name}.png").exists()
        for name in ["mae", "seasonal", "importance", "predictions"]
    )
