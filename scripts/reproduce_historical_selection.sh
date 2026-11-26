#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Requires successful primary and exploratory reproduction first.
uv sync --frozen --all-groups --python 3.12
uv run python -m chloride.historical_selection
uv run python -m chloride.verify_historical_selection
