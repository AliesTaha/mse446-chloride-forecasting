#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Requires primary feature preparation; weather responses are pinned for offline replay.
uv sync --frozen --all-groups --python 3.12
uv run python -m chloride.weather_experiment
uv run python -m chloride.verify_weather
uv run python -m chloride.weather_quality
