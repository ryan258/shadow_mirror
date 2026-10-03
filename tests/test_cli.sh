#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_DIR="$(mktemp -d)"
trap 'rm -rf "$TEST_DIR"' EXIT
export XDG_CONFIG_HOME="$TEST_DIR/config"
export PYTHONDONTWRITEBYTECODE=1
CLI="$PROJECT_DIR/bin/shadow-mirror"
unset OPENROUTER_API_KEY OPENROUTER_BASE_URL OPENROUTER_MODEL
printf 'Full piped thought, including a leading 1.' | "$CLI" e > "$TEST_DIR/output"
"$CLI" s >> "$TEST_DIR/output"
"$CLI" raw > "$TEST_DIR/raw"
[[ "$(cat "$TEST_DIR/raw")" == 'Full piped thought, including a leading 1.' ]]
"$CLI" find 'piped thought' > "$TEST_DIR/search"
[[ -s "$TEST_DIR/search" ]]
"$CLI" b > "$TEST_DIR/brief"
"$CLI" x --confirm > "$TEST_DIR/export"
"$CLI" --doctor > "$TEST_DIR/doctor"
ln -s "$CLI" "$TEST_DIR/short-command"
"$TEST_DIR/short-command" --help > /dev/null
printf 'CLI smoke checks passed.\n'
