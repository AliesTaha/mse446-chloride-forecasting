#!/usr/bin/env bash
# Complete technical replay. Does not edit the group's slide content or submit work.
set -euo pipefail
cd "$(dirname "$0")/.."

run_stage() {
    printf '\nRunning:'
    printf ' %s' "$@"
    printf '\n'
    "$@"
}

run_stage bash scripts/reproduce.sh
run_stage bash scripts/reproduce_exploratory.sh
run_stage bash scripts/reproduce_historical_selection.sh
run_stage bash scripts/reproduce_station_models.sh
run_stage uv run python scripts/audit_physical_sources.py \
    --snapshot-dir docs/source-snapshots/physical --output results/physical-source-replay
run_stage bash scripts/reproduce_weather.sh
run_stage uv run python scripts/verify_slides.py deliverables/chloride-slides-draft.pptx \
    --specification docs/receipts/slides-content.json --receipt results/presentation-content-check.json

run_stage uv run python scripts/verify_report.py

printf '\nAll technical reproduction stages completed successfully.\n'
printf 'Results and verification receipts: results/\n'
printf 'Group contributions, AI reflection and video still require human review.\n'
