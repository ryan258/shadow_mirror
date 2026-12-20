#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_DIR="$(mktemp -d)"
trap 'rm -rf "$TEST_DIR"' EXIT
export HOME="$TEST_DIR/home"
export XDG_CONFIG_HOME="$TEST_DIR/config"
export PYTHONDONTWRITEBYTECODE=1
CLI="$PROJECT_DIR/bin/shadow-mirror"
unset OPENROUTER_API_KEY OPENROUTER_BASE_URL OPENROUTER_MODEL SHADOW_MIRROR_LOCAL_KEY
printf 'Full piped thought, including a leading 1.' | "$CLI" e > "$TEST_DIR/output"
"$CLI" s >> "$TEST_DIR/output"
"$CLI" raw > "$TEST_DIR/raw"
[[ "$(cat "$TEST_DIR/raw")" == 'Full piped thought, including a leading 1.' ]]
"$CLI" find piped thought > "$TEST_DIR/search"
[[ $(< "$TEST_DIR/search") == *' | saved' ]]
"$CLI" b > "$TEST_DIR/brief"
"$CLI" x --confirm > "$TEST_DIR/export"
"$CLI" --doctor > "$TEST_DIR/doctor"
ln -s "$CLI" "$TEST_DIR/short-command"
"$TEST_DIR/short-command" --help > /dev/null

BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR"
printf 'another tool\n' > "$BIN_DIR/sm"
"$PROJECT_DIR/install.sh" > "$TEST_DIR/install"
[[ -L "$BIN_DIR/shadow-mirror" ]]
[[ $(< "$BIN_DIR/sm") == 'another tool' ]]
[[ $(< "$TEST_DIR/install") == *'Ready: shadow-mirror e'* ]]
"$BIN_DIR/shadow-mirror" --help > /dev/null
rm "$BIN_DIR/shadow-mirror"
printf 'another command\n' > "$BIN_DIR/shadow-mirror"
if "$PROJECT_DIR/install.sh" > "$TEST_DIR/blocked_install" 2>&1; then
    echo 'Installer should fail when both command names are occupied.' >&2
    exit 1
fi
[[ $(< "$BIN_DIR/shadow-mirror") == 'another command' ]]
[[ $(< "$TEST_DIR/blocked_install") == *'Both command names are occupied.'* ]]
printf 'CLI smoke checks passed.\n'
