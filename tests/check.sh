#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
export PYTHONDONTWRITEBYTECODE=1
bash -n bin/shadow-mirror install.sh tests/test_cli.sh tests/check.sh
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck bin/shadow-mirror install.sh tests/test_cli.sh tests/check.sh
else
    echo 'ShellCheck unavailable; shell lint skipped.'
fi
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash tests/test_cli.sh
git diff --check
