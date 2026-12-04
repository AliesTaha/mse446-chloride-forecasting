#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --frozen --python 3.12
uv run python -m chloride.download
uv run python -m chloride.data
cp config/models.json results/frozen-config.json
uv run python -m chloride.experiment evaluate
uv run python -m chloride.verify
uv run python -m chloride.backtest
uv run python -m chloride.diagnostics
uv run python -m chloride.verify_exploratory
