#!/usr/bin/env bash
# Complete technical replay. Does not edit the group's slide content or submit work.
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p results
status_file="results/reproduction-status.txt"
started_utc="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
current_stage="initializing"
completed_stages=0

write_status() {
    local temporary
    temporary="$(mktemp results/.reproduction-status.XXXXXX)"
    {
        printf 'state=%s\n' "$1"
        printf 'started_utc=%s\n' "$started_utc"
        printf 'updated_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        printf 'completed_stages=%s\n' "$completed_stages"
        printf 'last_stage=%s\n' "$current_stage"
        printf 'exit_code=%s\n' "$2"
    } > "$temporary"
    mv "$temporary" "$status_file"
}

finish() {
    local code=$?
    trap - EXIT
    if [[ "$code" -eq 0 ]]; then
        write_status succeeded "$code"
    else
        write_status failed "$code"
    fi
    exit "$code"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
write_status running pending

run_stage() {
    current_stage="$*"
    write_status running pending
    printf '\nRunning:'
    printf ' %s' "$@"
    printf '\n'
    "$@"
    completed_stages=$((completed_stages + 1))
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
