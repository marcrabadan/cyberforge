#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project="cf-protocol-${RANDOM}-$$"
output="${1:-protocol-evidence.jsonl}"
compose=(docker compose --project-name "$project" -f labs/protocols/compose.yaml)
trap '"${compose[@]}" down -v --remove-orphans >&2' EXIT
"${compose[@]}" build exercise
"${compose[@]}" up -d database broker identity
# Keep stdout machine-readable. Compose progress is emitted to stderr.
"${compose[@]}" run --rm -T exercise > "$output"
echo "Normalized evidence: $output"
