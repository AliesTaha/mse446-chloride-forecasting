"""Check a generated PPTX against its evidence-derived slide specification."""

import argparse
import hashlib
import json
import posixpath
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(pptx: Path, specification: Path):
    content = json.loads(specification.read_text())
    chart_count = 0
    with zipfile.ZipFile(pptx) as package:
        for index, slide in enumerate(content["slides"], 1):
            slide_path = f"ppt/slides/slide{index}.xml"
            tree = ET.fromstring(package.read(slide_path))
            text = " ".join(n.text or "" for n in tree.findall(".//a:t", NS))
            require(slide["title"] in text, f"Slide {index} title mismatch")
            rels = ET.fromstring(package.read(f"ppt/slides/_rels/slide{index}.xml.rels"))
            targets = {r.get("Id"): r.get("Target") for r in rels}

            def resolve(target, base=slide_path):
                return (
                    target.lstrip("/")
                    if target.startswith("/")
                    else posixpath.normpath(posixpath.join(posixpath.dirname(base), target))
                )

            note_links = [
                r.get("Target") for r in rels if r.get("Type", "").endswith("/notesSlide")
            ]
            require(len(note_links) == 1, f"Slide {index} notes relationship missing")
            notes_tree = ET.fromstring(package.read(resolve(note_links[0])))
            notes = " ".join(n.text or "" for n in notes_tree.findall(".//a:t", NS))
            require(slide["source"] in notes, f"Slide {index} source notes missing")
            if index <= content["main_slide_count"]:
                require("NARRATION DRAFT" in notes, f"Slide {index} narration missing")
            charts = tree.findall(".//c:chart", NS)
            require(
                len(charts) == int(slide["chart"] is not None),
                f"Slide {index} chart count mismatch",
            )
            if not charts:
                continue
            chart_count += 1
            chart_path = resolve(targets[charts[0].get(f"{{{NS['r']}}}id")])
            chart = ET.fromstring(package.read(chart_path))
            values = [
                [float(n.text) for n in series.findall(".//c:val/c:numRef/c:numCache/c:pt/c:v", NS)]
                for series in chart.findall(".//c:ser", NS)
            ]
            expected = [series["values"] for series in slide["chart"]["series"]]
            require(
                values == expected, f"Slide {index} chart values differ from source specification"
            )
    return {
        "status": "passed",
        "slides": len(content["slides"]),
        "main_narration_notes": content["main_slide_count"],
        "source_notes": len(content["slides"]),
        "native_chart_data_sets": chart_count,
        "pptx_sha256": hashlib.sha256(pptx.read_bytes()).hexdigest(),
        "specification_sha256": hashlib.sha256(specification.read_bytes()).hexdigest(),
        "scope": "Titles, source notes, narration presence and chart numeric caches; package/layout/workbook checks are separate.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pptx", type=Path)
    parser.add_argument("--specification", type=Path, default=Path("results/slides-content.json"))
    parser.add_argument(
        "--receipt", type=Path, default=Path("results/presentation-content-check.json")
    )
    args = parser.parse_args()
    result = verify(args.pptx, args.specification)
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
