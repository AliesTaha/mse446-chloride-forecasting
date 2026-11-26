"""Exercise publication failures with a real miniature Git archive."""

import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "package_review", Path(__file__).resolve().parents[1] / "scripts/package_review.py"
)
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("Packaging tests require Git; scientific archive reproduction does not")
    root = tmp_path / "repo"
    root.mkdir()
    for name in packager.REQUIRED:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture\n")
    fixture_hash = hashlib.sha256(b"fixture\n").hexdigest()
    (root / "docs/receipts/report-build.json").write_text(
        json.dumps(
            {
                "output_sha256": {"technical-report.pdf": fixture_hash},
                "builder_sha256": fixture_hash,
                "inputs": [{"path": "docs/receipts/weather-summary.json", "sha256": fixture_hash}],
            }
        )
    )
    (root / "SOURCE_REVISION").write_text("$Format:%H$\n")
    (root / ".gitattributes").write_text("SOURCE_REVISION export-subst\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Fixture",
        ],
        check=True,
    )
    monkeypatch.setattr(packager, "ROOT", root)
    return root


def test_valid_archive_publishes_matching_receipt_and_refuses_replacement(repo, tmp_path):
    output = tmp_path / "review.zip"
    receipt = packager.package(output)
    assert receipt == json.loads(output.with_suffix(".json").read_text())
    assert receipt["sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    original = output.read_bytes()
    with pytest.raises(FileExistsError, match="existing review artifact"):
        packager.package(output)
    assert output.read_bytes() == original
    assert not list(tmp_path.glob(".review-package-*"))


def test_missing_required_file_never_publishes_final_zip(repo, tmp_path):
    subprocess.run(["git", "-C", str(repo), "rm", "-q", "README.md"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Remove required file",
        ],
        check=True,
    )
    output = tmp_path / "incomplete.zip"
    with pytest.raises(ValueError, match="missing required review files"):
        packager.package(output)
    assert not output.exists() and not output.with_suffix(".json").exists()
    assert not list(tmp_path.glob(".review-package-*"))


def test_existing_receipt_is_never_overwritten(repo, tmp_path):
    output = tmp_path / "review.zip"
    receipt = output.with_suffix(".json")
    receipt.write_text("previous receipt")
    with pytest.raises(FileExistsError, match="existing review artifact"):
        packager.package(output)
    assert receipt.read_text() == "previous receipt"
    assert not output.exists()


def test_receipt_publication_collision_rolls_back_only_new_zip(repo, tmp_path, monkeypatch):
    output = tmp_path / "review.zip"
    receipt = output.with_suffix(".json")
    real_link = packager.os.link

    def competing_publication(source, destination):
        if Path(destination) == receipt:
            receipt.write_text("concurrent receipt")
        return real_link(source, destination)

    monkeypatch.setattr(packager.os, "link", competing_publication)
    with pytest.raises(FileExistsError):
        packager.package(output)
    assert not output.exists()
    assert receipt.read_text() == "concurrent receipt"
    assert not list(tmp_path.glob(".review-package-*"))


@pytest.mark.parametrize(
    "changed", ["deliverables/technical-report-draft.pdf", "src/chloride/report.py"]
)
def test_stale_report_binding_never_publishes(repo, tmp_path, changed):
    (repo / changed).write_text("changed after report build")
    subprocess.run(["git", "-C", str(repo), "add", changed], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Change bound report artifact",
        ],
        check=True,
    )
    output = tmp_path / "stale.zip"
    with pytest.raises(ValueError, match="Archive report binding differs"):
        packager.package(output)
    assert not output.exists() and not output.with_suffix(".json").exists()


def test_changed_report_input_prevents_archive_publication(repo, tmp_path):
    (repo / "docs/receipts/weather-summary.json").write_text('{"changed": true}')
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Changed input",
        ],
        check=True,
    )
    output = tmp_path / "stale-report.zip"
    with pytest.raises(ValueError, match="Archive report input differs"):
        packager.package(output)
    assert not output.exists()
    assert not output.with_suffix(".json").exists()
