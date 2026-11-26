"""Check that the delivered report matches its saved build receipt and builder."""

import argparse
import json
from pathlib import Path

from chloride.download import sha256_file


def verify(pdf, receipt, builder, root=Path(".")):
    record = json.loads(receipt.read_text())
    if sha256_file(pdf) != record["output_sha256"]["technical-report.pdf"]:
        raise ValueError("Delivered report PDF differs from its build receipt")
    if sha256_file(builder) != record["builder_sha256"]:
        raise ValueError("Report builder differs from the delivered report build receipt")
    checked = []
    for entry in record["inputs"]:
        path = Path(entry["path"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Invalid report input path: {path}")
        if path.parts[:2] == ("docs", "receipts"):
            source = root / path
            if not source.is_file():
                raise ValueError(f"Missing committed report input: {path}")
            if sha256_file(source) != entry["sha256"]:
                raise ValueError(f"Committed report input differs from build receipt: {path}")
            checked.append(str(path))
        elif not path.parts or path.parts[0] != "results":
            raise ValueError(f"Unrecognized report input location: {path}")
    return {
        "status": "passed",
        "pdf_sha256": sha256_file(pdf),
        "receipt_sha256": sha256_file(receipt),
        "numeric_inputs_recorded": len(record["inputs"]),
        "committed_inputs_verified": checked,
        "scope": "Delivered PDF and current report builder match the recorded build. Committed extension inputs match their build hashes. Generated primary inputs are recorded but not compared byte-for-byte across reruns; scientific replay verifies those separately. This check does not rerun models, verify scientific validity or establish visual quality.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, default=Path("deliverables/technical-report-draft.pdf"))
    parser.add_argument("--receipt", type=Path, default=Path("docs/receipts/report-build.json"))
    args = parser.parse_args()
    print(json.dumps(verify(args.pdf, args.receipt, Path("src/chloride/report.py")), indent=2))
