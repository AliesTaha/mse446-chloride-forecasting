#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Run scripts/reproduce.sh first. These extensions do not change the primary study.
uv sync --frozen --all-groups --python 3.12
uv run python -m chloride.download
uv run python -m chloride.verify
uv run python scripts/audit_primary_baseline.py
uv run python -m chloride.backtest
uv run python -m chloride.diagnostics
uv run python -m chloride.verify_exploratory
uv run python scripts/audit_prediction_sources.py
uv run python scripts/audit_all_history.py
uv run python scripts/audit_sampling_coverage.py
uv run python scripts/audit_spatial_uncertainty.py
