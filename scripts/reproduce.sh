#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --frozen --all-groups --python 3.12
uv run python -m chloride.download
uv run python -m chloride.data
cp docs/receipts/frozen-config.json results/frozen-config.json
uv run python -m chloride.experiment evaluate
uv run python -m chloride.verify
uv run python scripts/audit_saved_models.py
uv run --all-groups python -m chloride.report
uv run pytest -q
