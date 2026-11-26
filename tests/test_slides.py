"""Verify semantic integrity of the committed deck without an authoring runtime."""

import importlib.util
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
    assert receipt["slides"] == 18
    assert receipt["main_narration_notes"] == 14
    assert receipt["native_chart_data_sets"] == 8


@pytest.mark.parametrize(
    ("path_pattern", "old", "new", "message"),
    [
        ("ppt/slides/slide2.xml", "Target: chloride", "Target: sodium", "body mismatch"),
        (
            "ppt/notesSlides/",
            "Can recent measurements",
            "Can unrelated measurements",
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
