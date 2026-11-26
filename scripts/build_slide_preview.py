"""Package reviewed slide PNGs as a bookmarked visual PDF (not editable slides).

Input images must be the reviewed final-export renders. This utility does not
render PowerPoint itself; its receipt records the exact inputs for review.
"""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
from reportlab.pdfgen import canvas


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(render_directory: Path, specification: Path, output: Path):
    content = json.loads(specification.read_text())
    images = [render_directory / f"final-{i:02d}.png" for i in range(1, len(content["slides"]) + 1)]
    if output.exists() or output.with_suffix(".json").exists():
        raise FileExistsError("Use a new preview filename; existing previews are not replaced")
    # Validate the entire input set before writing any PDF pages.
    for path in images:
        with Image.open(path) as image:
            if image.size != (1280, 720):
                raise ValueError(f"Expected reviewed 1280x720 render: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output), pagesize=(960, 540), pageCompression=1)
    pdf.setTitle("Chloride forecasting - visual slide preview - draft")
    pdf.setAuthor("MSE 446 Group 7 - AI-assisted draft for team review")
    pdf.setSubject("Raster visual preview; use the editable PPTX and narration for final recording")
    for index, (path, slide) in enumerate(zip(images, content["slides"], strict=True), 1):
        key = f"slide-{index}"
        pdf.bookmarkPage(key)
        pdf.addOutlineEntry(f"{index}. {slide['title']}", key)
        pdf.drawImage(str(path), 0, 0, width=960, height=540)
        pdf.showPage()
    pdf.save()
    receipt = {
        "status": "generated; render and inspect before delivery",
        "pages": len(images),
        "pdf_sha256": sha256(output),
        "specification_sha256": sha256(specification),
        "image_sha256": {p.name: sha256(p) for p in images},
        "limits": "Raster 1280x720 previews without selectable slide text or speaker notes. No native PowerPoint execution is implied. Slide 14 remains group-owned unfinished content.",
    }
    output.with_suffix(".json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("render_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--specification", type=Path, default=Path("docs/receipts/slides-content.json")
    )
    args = parser.parse_args()
    print(json.dumps(build(args.render_directory, args.specification, args.output), indent=2))
