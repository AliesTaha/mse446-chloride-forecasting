import io
import shutil
import subprocess
import zipfile

import pytest

from chloride.provenance import code_provenance


def git(root, *args):
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        stderr=subprocess.DEVNULL,
    )


def test_plain_copy_has_explicitly_unavailable_revision(tmp_path):
    (tmp_path / "SOURCE_REVISION").write_text("$Format:%H$\n")
    assert code_provenance(tmp_path) == {
        "git_commit": None,
        "revision_source": "unavailable",
        "git_worktree_status": None,
    }


@pytest.mark.skipif(shutil.which("git") is None, reason="This fixture creates a Git repository")
def test_git_archive_expands_revision_and_runs_without_git_directory(tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    git(checkout, "init")
    (checkout / ".gitattributes").write_text("SOURCE_REVISION export-subst\n")
    (checkout / "SOURCE_REVISION").write_text("$Format:%H$\n")
    git(checkout, "add", ".")
    git(checkout, "commit", "-m", "fixture")
    revision = git(checkout, "rev-parse", "HEAD").decode().strip()
    assert code_provenance(checkout) == {
        "git_commit": revision,
        "revision_source": "git",
        "git_worktree_status": [],
    }
    with zipfile.ZipFile(io.BytesIO(git(checkout, "archive", "--format=zip", "HEAD"))) as archive:
        extracted = tmp_path / "extracted"
        archive.extractall(extracted)
    assert not (extracted / ".git").exists()
    assert code_provenance(extracted) == {
        "git_commit": revision,
        "revision_source": "archive-marker",
        "git_worktree_status": None,
    }
    (checkout / "SOURCE_REVISION").write_text("edited")
    assert code_provenance(checkout)["git_worktree_status"] == [" M SOURCE_REVISION"]


@pytest.mark.skipif(shutil.which("git") is None, reason="This fixture creates a Git repository")
def test_nested_copy_does_not_claim_parent_repository_revision(tmp_path):
    git(tmp_path, "init")
    (tmp_path / "tracked").write_text("parent project")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "parent fixture")
    nested = tmp_path / "unrelated-extracted-project"
    nested.mkdir()
    (nested / "SOURCE_REVISION").write_text("a" * 40)
    result = code_provenance(nested)
    assert result["git_commit"] == "a" * 40
    assert result["revision_source"] == "archive-marker"
    assert result["git_worktree_status"] is None


def test_archive_marker_works_without_git_executable(tmp_path, monkeypatch):
    (tmp_path / "SOURCE_REVISION").write_text("b" * 40)

    def missing_git(*args, **kwargs):
        raise FileNotFoundError("git not installed")

    monkeypatch.setattr(subprocess, "check_output", missing_git)
    assert code_provenance(tmp_path)["git_commit"] == "b" * 40
