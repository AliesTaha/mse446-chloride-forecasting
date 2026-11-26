"""Identify source revisions in Git checkouts and exported review archives."""

import re
import subprocess
from pathlib import Path


def code_provenance(root: Path | None = None) -> dict:
    """Never attribute an extracted project to an unrelated enclosing repository.

    Git archives expand SOURCE_REVISION through export-subst. The marker records
    the export revision, not proof that extracted files were never edited; the
    evaluation's source-file hashes independently describe the code actually run.
    """
    root = (root or Path(__file__).resolve().parents[2]).resolve()
    try:
        top = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if Path(top).resolve() == root:
            revision = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            status = subprocess.check_output(
                ["git", "-C", str(root), "status", "--porcelain"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).splitlines()
            return {"git_commit": revision, "revision_source": "git", "git_worktree_status": status}
    except (OSError, subprocess.CalledProcessError):
        pass
    marker = root / "SOURCE_REVISION"
    revision = marker.read_text().strip() if marker.is_file() else ""
    if re.fullmatch(r"[0-9a-f]{40}", revision):
        return {
            "git_commit": revision,
            "revision_source": "archive-marker",
            "git_worktree_status": None,
        }
    return {"git_commit": None, "revision_source": "unavailable", "git_worktree_status": None}
