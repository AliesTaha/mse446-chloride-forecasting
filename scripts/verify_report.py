"""Check that the delivered report matches its saved build receipt and builder."""

import argparse
import json
from pathlib import Path

from chloride.download import sha256_file


def verify(pdf, receipt, builder):
    record = json.loads(receipt.read_text())
    if sha256_file(pdf) != record["output_sha256"]["technical-report.pdf"]:
        raise ValueError("Delivered report PDF differs from its build receipt")
    if sha256_file(builder) != record["builder_sha256"]:
        raise ValueError("Report builder differs from the delivered report build receipt")
    return {
        "status": "passed",
        "pdf_sha256": sha256_file(pdf),
        "receipt_sha256": sha256_file(receipt),
        "numeric_inputs_recorded": len(record["inputs"]),
        "scope": "Delivered PDF and current report builder match the recorded build. Input hashes are recorded but this delivery check does not re-open all source inputs, rerun models, verify scientific validity or establish visual quality.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, default=Path("deliverables/technical-report-draft.pdf"))
    parser.add_argument("--receipt", type=Path, default=Path("docs/receipts/report-build.json"))
    args = parser.parse_args()
    print(json.dumps(verify(args.pdf, args.receipt, Path("src/chloride/report.py")), indent=2))
