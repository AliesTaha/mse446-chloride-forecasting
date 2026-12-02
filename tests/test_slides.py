"""Verify semantic integrity of the committed deck without an authoring runtime."""

import importlib.util
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("slide_verifier", ROOT / "scripts/verify_slides.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
DECK = ROOT / "deliverables/chloride-slides-draft.pptx"
SPECIFICATION = ROOT / "docs/receipts/slides-content.json"


def test_committed_deck_matches_complete_content_specification():
    receipt = module.verify(DECK, SPECIFICATION)
    assert receipt["slides"] == 17
    assert receipt["main_narration_notes"] == 13
    assert receipt["native_chart_data_sets"] == 8


@pytest.mark.parametrize(
    ("path_pattern", "old", "new", "message"),
    [
        ("ppt/slides/slide2.xml", "Target: chloride", "Target: sodium", "body mismatch"),
        (
            "ppt/notesSlides/",
            "whether recent measurements",
            "whether unrelated measurements",
            "narration differs",
        ),
        ("/charts/", ">Last reading<", ">Changed category<", "category labels mismatch"),
        ("/charts/", '<c:min val="0"', '<c:min val="20"', "bar axis must start at zero"),
    ],
)
def test_deck_verifier_rejects_semantic_drift(tmp_path, path_pattern, old, new, message):
    changed = False
    output = tmp_path / "changed.pptx"
    with zipfile.ZipFile(DECK) as source, zipfile.ZipFile(output, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if not changed and path_pattern in name and old.encode() in data:
                data = data.replace(old.encode(), new.encode(), 1)
                changed = True
            target.writestr(name, data)
    assert changed, "Fixture mutation must affect an actual exported field"
    with pytest.raises(ValueError, match=message):
        module.verify(output, SPECIFICATION)


def test_deck_verifier_rejects_extra_slide(tmp_path):
    output = tmp_path / "extra.pptx"
    with zipfile.ZipFile(DECK) as source, zipfile.ZipFile(output, "w") as target:
        for name in source.namelist():
            target.writestr(name, source.read(name))
        target.writestr("ppt/slides/slide19.xml", source.read("ppt/slides/slide1.xml"))
    with pytest.raises(ValueError, match="slide count differs"):
        module.verify(output, SPECIFICATION)


@pytest.mark.parametrize("mutation", ["swap", "duplicate", "omit", "unresolved"])
def test_deck_verifier_checks_actual_playback_order(tmp_path, mutation):
    output = tmp_path / "order.pptx"
    with zipfile.ZipFile(DECK) as source, zipfile.ZipFile(output, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "ppt/presentation.xml":
                tree = ET.fromstring(data)
                entries = tree.find("p:sldIdLst", module.NS)
                relationship = f"{{{module.NS['r']}}}id"
                first, second = entries[0].get(relationship), entries[1].get(relationship)
                if mutation == "swap":
                    entries[0].set(relationship, second)
                    entries[1].set(relationship, first)
                elif mutation == "duplicate":
                    entries[1].set(relationship, first)
                elif mutation == "omit":
                    entries.remove(entries[0])
                else:
                    entries[0].set(relationship, "missing-relationship")
                data = ET.tostring(tree)
            target.writestr(name, data)
    message = {
        "swap": "Slide 1 title mismatch",
        "duplicate": "exactly once",
        "omit": "exactly once",
        "unresolved": "relationship missing",
    }[mutation]
    with pytest.raises(ValueError, match=message):
        module.verify(output, SPECIFICATION)


def test_displayed_code_is_bound_to_current_implementation(tmp_path):
    source = tmp_path / "src/chloride/data.py"
    source.parent.mkdir(parents=True)
    source.write_text((ROOT / "src/chloride/data.py").read_text())
    module.verify(DECK, SPECIFICATION, source_root=tmp_path)
    source.write_text(source.read_text().replace("good = idx >= 2", "good = idx >= 3"))
    with pytest.raises(ValueError, match="code excerpt differs from current source"):
        module.verify(DECK, SPECIFICATION, source_root=tmp_path)


def test_code_slide_requires_a_source_location(tmp_path):
    content = json.loads(SPECIFICATION.read_text())
    for slide in content["slides"]:
        if slide.get("code"):
            slide.pop("code_source")
    changed = tmp_path / "spec.json"
    changed.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="code source missing"):
        module.verify(DECK, changed)
