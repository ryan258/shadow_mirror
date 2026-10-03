#!/usr/bin/env bash
set -euo pipefail
umask 077
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/shadow_mirror"
BIN_DIR="${HOME}/.local/bin"
python3 -c 'import sys; sys.exit("Python 3.10+ is required.") if sys.version_info < (3, 10) else None'
mkdir -p "$BIN_DIR"
# Initializes private directories without touching existing entries or contacting a model.
python3 "$PROJECT_DIR/scripts/cli.py" --doctor
if [[ ! -f "${CONFIG_DIR}/.env" ]]; then
    (set -o noclobber; cat "${PROJECT_DIR}/.env.example" > "${CONFIG_DIR}/.env")
fi
if [[ -L "${CONFIG_DIR}/.env" ]]; then
    echo "Refusing a symlinked .env file." >&2
    exit 1
fi
chmod 600 "${CONFIG_DIR}/.env"
for command_name in shadow-mirror sm; do
    destination="${BIN_DIR}/${command_name}"
    if [[ -e "$destination" || -L "$destination" ]]; then
        if [[ -L "$destination" && "$(readlink "$destination")" == "${PROJECT_DIR}/bin/shadow-mirror" ]]; then
            continue
        fi
        echo "Preserved existing command: $destination"
        continue
    fi
    ln -s "${PROJECT_DIR}/bin/shadow-mirror" "$destination"
done
echo 'Ready: sm e saves a thought; sm r reviews; sm b prepares a brief. AI is off until configured.'
echo "Keep this checkout in place and ensure ${BIN_DIR} is on PATH. See README.md for one-time model setup."
