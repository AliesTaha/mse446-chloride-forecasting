"""Check a generated PPTX against its evidence-derived slide specification."""

import argparse
import ast
import hashlib
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(pptx: Path, specification: Path, *, source_root=None):
    content = json.loads(specification.read_text())
    source_root = (
        Path(source_root) if source_root is not None else Path(__file__).resolve().parents[1]
    )
    chart_count = 0
    with zipfile.ZipFile(pptx) as package:
        actual_slides = [
            name for name in package.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
        ]
        require(
            len(actual_slides) == len(content["slides"]),
            "PPTX slide count differs from specification",
        )
        # Slide filenames do not determine playback order. Follow the presentation's
        # relationship IDs, then verify each displayed position against the script.
        presentation = ET.fromstring(package.read("ppt/presentation.xml"))
        presentation_rels = ET.fromstring(package.read("ppt/_rels/presentation.xml.rels"))
        slide_targets = {
            rel.get("Id"): rel.get("Target")
            for rel in presentation_rels
            if rel.get("Type", "").endswith("/slide") and rel.get("TargetMode") != "External"
        }
        ordered_paths = []
        for entry in presentation.findall("p:sldIdLst/p:sldId", NS):
            target = slide_targets.get(entry.get(f"{{{NS['r']}}}id"))
            require(bool(target), "Presentation slide relationship missing or external")
            ordered_paths.append(
                target.lstrip("/")
                if target.startswith("/")
                else posixpath.normpath(posixpath.join("ppt", target))
            )
        require(
            len(ordered_paths) == len(actual_slides)
            and len(set(ordered_paths)) == len(ordered_paths)
            and set(ordered_paths) == set(actual_slides),
            "Presentation slide order must reference every packaged slide exactly once",
        )
        for index, (slide, slide_path) in enumerate(
            zip(content["slides"], ordered_paths, strict=True), 1
        ):
            tree = ET.fromstring(package.read(slide_path))
            text = " ".join(n.text or "" for n in tree.findall(".//a:t", NS))
            normalized_text = " ".join(text.split())
            for field in ["title", "body", "code"]:
                if slide.get(field):
                    require(
                        " ".join(slide[field].split()) in normalized_text,
                        f"Slide {index} {field} mismatch",
                    )
            if slide.get("code"):
                location = slide.get("code_source")
                require(isinstance(location, dict), f"Slide {index} code source missing")
                path = source_root / location["path"]
                require(path.is_file(), f"Slide {index} code source file missing")
                source = path.read_text()
                functions = [
                    node
                    for node in ast.parse(source).body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == location["function"]
                ]
                require(len(functions) == 1, f"Slide {index} code source function missing")
                actual_code = ast.get_source_segment(source, functions[0])
                # Ignore display indentation, but require the consecutive lines of
                # the excerpt to occur inside the named implementation function.
                normalize = lambda value: "\n".join(line.strip() for line in value.splitlines())
                require(
                    normalize(slide["code"]) in normalize(actual_code),
                    f"Slide {index} code excerpt differs from current source function",
                )
            rels_path = posixpath.join(
                posixpath.dirname(slide_path), "_rels", posixpath.basename(slide_path) + ".rels"
            )
            rels = ET.fromstring(package.read(rels_path))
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
                require(
                    bool(slide.get("narration")), f"Slide {index} specification narration missing"
                )
                require(
                    " ".join(slide["narration"].split()) in " ".join(notes.split()),
                    f"Slide {index} narration differs from script",
                )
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
            minimum = chart.find(".//c:valAx/c:scaling/c:min", NS)
            require(
                minimum is not None and float(minimum.get("val")) == 0,
                f"Slide {index} bar axis must start at zero",
            )
            values = [
                [float(n.text) for n in series.findall(".//c:val/c:numRef/c:numCache/c:pt/c:v", NS)]
                for series in chart.findall(".//c:ser", NS)
            ]
            for series, specification_series in zip(
                chart.findall(".//c:ser", NS), slide["chart"]["series"], strict=True
            ):
                label = series.findtext("c:tx/c:v", namespaces=NS)
                categories = [
                    node.text for node in series.findall("c:cat/c:strRef/c:strCache/c:pt/c:v", NS)
                ]
                require(
                    label == specification_series["name"],
                    f"Slide {index} chart series label mismatch",
                )
                require(
                    categories == slide["chart"]["categories"],
                    f"Slide {index} chart category labels mismatch",
                )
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
        "scope": "Displayed slide order/count, titles, body/code text, source notes, exact narration text, code excerpt against its source function and chart labels/numeric caches and zero-based bar axes; package/layout/workbook checks are separate.",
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
