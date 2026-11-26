"""Export the committed project as a source ZIP, without bulk model data or local environments."""

import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "mse446-chloride-forecasting/"


def package(output: Path) -> dict:
    status = subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain"], text=True)
    if status:
        raise ValueError("Commit or resolve worktree changes before packaging a review revision")
    revision = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    if output.exists():
        raise FileExistsError(f"Refusing to replace an existing review archive: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "archive",
            "--format=zip",
            f"--prefix={PREFIX}",
            "-o",
            str(output.resolve()),
            revision,
        ],
        check=True,
    )
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        required = [
            "SOURCE_REVISION",
            "README.md",
            "uv.lock",
            "pyproject.toml",
            "scripts/reproduce.sh",
            "scripts/reproduce_all.sh",
            "scripts/audit_sampling_coverage.py",
            "docs/receipts/sampling-coverage.json",
            "scripts/reproduce_exploratory.sh",
            "scripts/reproduce_historical_selection.sh",
            "scripts/audit_prediction_sources.py",
            "scripts/audit_all_history.py",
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
            "src/chloride/provenance.py",
            "docs/receipts/frozen-config.json",
            "docs/receipts/source-manifest.json",
            "docs/video-script.md",
            "deliverables/chloride-slides-draft.pptx",
            "deliverables/technical-report-draft.pdf",
        ]
        missing = [name for name in required if PREFIX + name not in names]
        if missing:
            raise ValueError(f"Archive is missing required review files: {missing}")
        if archive.read(PREFIX + "SOURCE_REVISION").decode().strip() != revision:
            raise ValueError("SOURCE_REVISION was not expanded to the packaged commit")
        forbidden = [".git/", ".venv/", "data/", "results/"]
        if any(name.startswith(PREFIX + path) for path in forbidden for name in names):
            raise ValueError(
                "Archive contains a local environment, raw data, results or Git internals"
            )
    receipt = {
        "status": "packaged; extracted execution must be verified separately",
        "revision": revision,
        "archive": str(output),
        "members": len(names),
        "bytes": output.stat().st_size,
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "group_work_pending": [
            "AI reflection",
            "actual contributions",
            "rehearsal",
            "video",
            "submission",
        ],
    }
    output.with_suffix(".json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.output), indent=2))
