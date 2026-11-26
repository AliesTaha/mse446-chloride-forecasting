"""Export a validated source ZIP without publishing incomplete review packages."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "mse446-chloride-forecasting/"

REQUIRED = [
    "SOURCE_REVISION",
    "README.md",
    "uv.lock",
    "pyproject.toml",
    "scripts/reproduce.sh",
    "scripts/reproduce_all.sh",
    "scripts/verify_report.py",
    "src/chloride/report.py",
    "docs/receipts/report-build.json",
    "scripts/reproduce_weather.sh",
    "scripts/reproduce_station_models.sh",
    "scripts/audit_station_model_errors.py",
    "scripts/audit_station_gap_coverage.py",
    "docs/station-gap-protocol.md",
    "docs/receipts/station-gap-coverage.json",
    "docs/receipts/station-model-error-audit.json",
    "src/chloride/station_models.py",
    "src/chloride/verify_station_models.py",
    "docs/station-model-protocol.md",
    "docs/receipts/station-model-summary.json",
    "src/chloride/weather_data.py",
    "src/chloride/weather_quality.py",
    "docs/receipts/weather-source-quality.json",
    "src/chloride/weather_experiment.py",
    "src/chloride/verify_weather.py",
    "docs/receipts/weather-acquisition.json",
    "docs/receipts/weather-summary.json",
    "docs/weather-extension-protocol.md",
    "scripts/audit_sampling_coverage.py",
    "scripts/audit_spatial_uncertainty.py",
    "docs/receipts/spatial-uncertainty.json",
    "docs/receipts/sampling-coverage.json",
    "scripts/reproduce_exploratory.sh",
    "scripts/reproduce_historical_selection.sh",
    "scripts/audit_prediction_sources.py",
    "scripts/audit_all_history.py",
    "scripts/audit_saved_models.py",
    "src/chloride/historical_selection.py",
    "src/chloride/verify_historical_selection.py",
    "docs/receipts/historical-selection-summary.json",
    "docs/receipts/prediction-source-audit.json",
    "docs/start-here.md",
    "scripts/audit_physical_sources.py",
    "docs/source-snapshots/physical/flow-stations.json.gz",
    "docs/source-snapshots/physical/climate-stations.json.gz",
    "docs/source-snapshots/physical/pilot-flow-2019.json.gz",
    "docs/source-snapshots/physical/pilot-climate-2019.json.gz",
    "docs/source-snapshots/weather/604S003.json.gz",
    "docs/source-snapshots/weather/6139449.json.gz",
    "docs/source-snapshots/weather/6152695.json.gz",
    "docs/source-snapshots/weather/6155750.json.gz",
    "docs/source-snapshots/weather/6155878.json.gz",
    "docs/source-snapshots/weather/6158350.json.gz",
    "docs/source-snapshots/weather/615S001.json.gz",
    "src/chloride/provenance.py",
    "docs/receipts/frozen-config.json",
    "docs/receipts/source-manifest.json",
    "docs/video-script.md",
    "deliverables/chloride-slides-draft.pptx",
    "deliverables/technical-report-draft.pdf",
]


def inspect_archive(path: Path, revision: str) -> int:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        missing = [name for name in REQUIRED if PREFIX + name not in names]
        if missing:
            raise ValueError(f"Archive is missing required review files: {missing}")
        if archive.read(PREFIX + "SOURCE_REVISION").decode().strip() != revision:
            raise ValueError("SOURCE_REVISION was not expanded to the packaged commit")
        report = json.loads(archive.read(PREFIX + "docs/receipts/report-build.json"))
        for member, expected in [
            (
                "deliverables/technical-report-draft.pdf",
                report["output_sha256"]["technical-report.pdf"],
            ),
            ("src/chloride/report.py", report["builder_sha256"]),
        ]:
            if hashlib.sha256(archive.read(PREFIX + member)).hexdigest() != expected:
                raise ValueError(f"Archive report binding differs: {member}")
        for entry in report["inputs"]:
            member = Path(entry["path"])
            if member.is_absolute() or ".." in member.parts:
                raise ValueError(f"Invalid report input path: {member}")
            if member.parts[:2] == ("docs", "receipts"):
                name = PREFIX + member.as_posix()
                if name not in names:
                    raise ValueError(f"Archive missing committed report input: {member}")
                if hashlib.sha256(archive.read(name)).hexdigest() != entry["sha256"]:
                    raise ValueError(f"Archive report input differs: {member}")
            elif not member.parts or member.parts[0] != "results":
                raise ValueError(f"Unrecognized report input location: {member}")
        forbidden = [".git/", ".venv/", "data/", "results/"]
        if any(name.startswith(PREFIX + path) for path in forbidden for name in names):
            raise ValueError(
                "Archive contains a local environment, raw data, results or Git internals"
            )
    return len(names)


def package(output: Path) -> dict:
    status = subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain"], text=True)
    if status:
        raise ValueError("Commit or resolve worktree changes before packaging a review revision")
    revision = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    receipt_path = output.with_suffix(".json")
    if output == receipt_path:
        raise ValueError("Archive and receipt paths must differ; use a .zip output")
    for path in (output, receipt_path):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Refusing to replace an existing review artifact: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Stage on the destination filesystem. Neither final filename is exposed
    # until the ZIP passes every content check and its receipt is ready.
    with tempfile.TemporaryDirectory(prefix=".review-package-", dir=output.parent) as temporary:
        candidate = Path(temporary) / "review.zip"
        subprocess.run(
            [
                "git",
                "-C",
                str(ROOT),
                "archive",
                "--format=zip",
                f"--prefix={PREFIX}",
                "-o",
                str(candidate.resolve()),
                revision,
            ],
            check=True,
        )
        members = inspect_archive(candidate, revision)
        receipt = {
            "status": "packaged; extracted execution must be verified separately",
            "revision": revision,
            "archive": str(output),
            "members": members,
            "bytes": candidate.stat().st_size,
            "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
            "group_work_pending": [
                "AI reflection",
                "actual contributions",
                "rehearsal",
                "video",
                "submission",
            ],
        }
        candidate_receipt = Path(temporary) / "review.json"
        candidate_receipt.write_text(json.dumps(receipt, indent=2) + "\n")
        # Hard-link publication is atomic and refuses a concurrently created
        # destination, unlike replace(). Both supported platforms allow it.
        os.link(candidate, output)
        try:
            os.link(candidate_receipt, receipt_path)
        except OSError:
            # Roll back only our own ZIP if receipt publication fails.
            if output.exists() and os.path.samefile(candidate, output):
                output.unlink()
            raise
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.output), indent=2))
