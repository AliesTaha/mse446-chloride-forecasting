"""Report smoke test and protection against stale hardcoded findings."""

import hashlib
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
    local_receipts = tmp_path / "receipts"
    local_receipts.mkdir()
    for name in [
        "earlier-year-summary.json",
        "diagnostics-summary.json",
        "physical-source-summary.json",
        "historical-selection-summary.json",
        "sampling-coverage.json",
        "spatial-uncertainty.json",
        "weather-summary.json",
        "weather-source-quality.json",
        "prediction-source-audit.json",
        "station-model-summary.json",
        "station-gap-coverage.json",
    ]:
        shutil.copyfile(RECEIPTS / name, local_receipts / name)
    historical_path = local_receipts / "historical-selection-summary.json"
    historical = json.loads(historical_path.read_text())
    historical["pooled_comparison"]["boosting"]["historical_selection"]["mae"] = 99.25
    historical_path.write_text(json.dumps(historical))
    station_path = local_receipts / "station-model-summary.json"
    station = json.loads(station_path.read_text())
    station["pooled_descriptive"]["metrics"]["ridge_station"]["mae"] = 77.25
    station_path.write_text(json.dumps(station))
    gap_path = local_receipts / "station-gap-coverage.json"
    gap = json.loads(gap_path.read_text())
    above = next(group for group in gap["pooled"]["groups"] if group["gap_group"] == "above")
    above["metrics"]["ridge_station"]["squared_error_share"] = 0.1234
    gap_path.write_text(json.dumps(gap))
    build(root=tmp_path, receipts=local_receipts)
    assert (tmp_path / "technical-report.pdf").read_bytes().startswith(b"%PDF-")
    sections = json.loads((tmp_path / "report-content.json").read_text())
    text = "\n".join(p for _, paragraphs in sections for p in paragraphs)
    assert "boosting MAE 99.25 mg/L" in text
    assert "local Ridge 77.25" in text
    assert "contribute 12.3% of local Ridge squared error" in text
    assert "179 forecasts at 4 sites" in text
    assert "2,000 test exceedances" in text
    assert "detected 1,500" in text
    assert "raised 400 false alarms" in text
    assert "No separate classifier was trained" not in text
    assert "not a nested historical model-selection simulation" in text
    assert len([heading for heading, _ in sections if heading.startswith("Appendix")]) == 6
    sources = json.loads((tmp_path / "report-sources.json").read_text())
    assert len(sources["inputs"]) == 17
    assert len(sources["output_sha256"]) == 10
    for name, checksum in sources["output_sha256"].items():
        assert hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() == checksum
    assert all(len(source["sha256"]) == 64 for source in sources["inputs"])
    assert all(
        (tmp_path / "figures" / f"{name}.png").exists()
        for name in ["mae", "seasonal", "importance", "predictions", "weather"]
    )
