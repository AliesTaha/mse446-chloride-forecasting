#!/usr/bin/env bash
# Retrospective pooled/local comparison; fixed features, cohorts and alpha.
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --frozen --all-groups --python 3.12
uv run python -m chloride.download
uv run python -m chloride.station_models
uv run python -m chloride.verify_station_models
uv run python scripts/audit_station_model_errors.py
uv run python scripts/audit_station_gap_coverage.py
