#!/usr/bin/env bash
set -euo pipefail
umask 077
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/shadow_mirror"
BIN_DIR="${HOME}/.local/bin"
python3 -c 'import sys; sys.exit("Python 3.10+ is required.") if sys.version_info < (3, 10) else None'
if [[ -L "${CONFIG_DIR}/.env" || ( -e "${CONFIG_DIR}/.env" && ! -f "${CONFIG_DIR}/.env" ) ]]; then
    echo "Expected a regular .env file at ${CONFIG_DIR}/.env." >&2
    exit 1
fi
mkdir -p "$BIN_DIR"
# Initialize private directories and reconcile local metadata without contacting a model.
PYTHONDONTWRITEBYTECODE=1 python3 "$PROJECT_DIR/scripts/cli.py" --doctor
if [[ ! -f "${CONFIG_DIR}/.env" ]]; then
    (set -o noclobber; cat "${PROJECT_DIR}/.env.example" > "${CONFIG_DIR}/.env")
fi
if [[ -L "${CONFIG_DIR}/.env" ]]; then
    echo "Refusing a symlinked .env file." >&2
    exit 1
fi
chmod 600 "${CONFIG_DIR}/.env"
available_command=
for command_name in shadow-mirror sm; do
    destination="${BIN_DIR}/${command_name}"
    if [[ -e "$destination" || -L "$destination" ]]; then
        if [[ -L "$destination" && "$(readlink "$destination")" == "${PROJECT_DIR}/bin/shadow-mirror" ]]; then
            available_command="$command_name"
            continue
        fi
        echo "Preserved existing command: $destination"
        continue
    fi
    ln -s "${PROJECT_DIR}/bin/shadow-mirror" "$destination"
    available_command="$command_name"
done
if [[ -z "$available_command" ]]; then
    echo "Both command names are occupied. Run ${PROJECT_DIR}/bin/shadow-mirror directly or set up a different alias." >&2
    exit 1
fi
echo "Ready: $available_command e saves a thought. Use $available_command doctor to check the current mode."
echo "Keep this checkout in place and ensure ${BIN_DIR} is on PATH. See README.md for one-time model setup."
