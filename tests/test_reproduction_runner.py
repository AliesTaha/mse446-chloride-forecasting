"""Exercise runner orchestration without downloading data or fitting models."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize("fail_stage", [None, "scripts/reproduce_historical_selection.sh"])
def test_runner_status_and_fail_fast(tmp_path, fail_stage):
    shell = shutil.which("bash")
    if shell is None:
        pytest.skip("Bash is required to run the shell orchestration test")
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    original = Path(__file__).resolve().parents[1] / "scripts/reproduce_all.sh"
    shutil.copyfile(original, scripts / original.name)
    commands = tmp_path / "bin"
    commands.mkdir()
    # Replace only stage commands. Date, mktemp and mv remain real utilities.
    stub = f"""#!{shell}
printf '%s\\n' "$*" >> "$CALL_LOG"
if [[ -n "${{FAIL_STAGE:-}}" && "$*" == "$FAIL_STAGE" ]]; then
    exit 23
fi
"""
    for name in ["bash", "uv"]:
        command = commands / name
        command.write_text(stub)
        command.chmod(0o755)
    env = {
        **os.environ,
        "PATH": str(commands) + os.pathsep + os.environ.get("PATH", ""),
        "CALL_LOG": str(tmp_path / "calls.txt"),
        "FAIL_STAGE": fail_stage or "",
    }
    status_path = tmp_path / "results/reproduction-status.txt"
    status_path.parent.mkdir()
    status_path.write_text("state=succeeded\nold_run=true\n")
    result = subprocess.run(
        [shell, str(scripts / original.name)], env=env, capture_output=True, check=False, timeout=20
    )
    status = dict(line.split("=", 1) for line in status_path.read_text().splitlines())
    calls = (tmp_path / "calls.txt").read_text().splitlines()
    assert "old_run" not in status
    assert status["started_utc"].endswith("Z")
    assert not list(status_path.parent.glob(".reproduction-status.*"))
    if fail_stage:
        assert result.returncode == 23
        assert status["state"] == "failed"
        assert status["exit_code"] == "23"
        assert status["completed_stages"] == "2"
        assert status["last_stage"] == "bash " + fail_stage
        assert len(calls) == 3
        assert b"completed successfully" not in result.stdout
    else:
        assert result.returncode == 0, result.stderr.decode()
        assert status["state"] == "succeeded"
        assert status["exit_code"] == "0"
        assert status["completed_stages"] == "8"
        assert len(calls) == 8
        assert b"completed successfully" in result.stdout
