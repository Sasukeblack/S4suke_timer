#!/usr/bin/env bash
# Installer for S4suke_timer
# copyright (C) 2026 Neal Goko/ sasukeblack
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_BIN="${HOME}/.local/bin"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/S4suke_timer"

chmod +x "${SCRIPT_DIR}/S4suke_timer"
mkdir -p "${TARGET_BIN}" "${CONFIG_DIR}"
ln -sf "${SCRIPT_DIR}/S4suke_timer" "${TARGET_BIN}/S4suke_timer"

if [[ ! -f "${CONFIG_DIR}/S4suke_timer.conf" ]]; then
    cp "${SCRIPT_DIR}/S4suke_timer.conf" "${CONFIG_DIR}/S4suke_timer.conf"
    echo "Created config at ${CONFIG_DIR}/S4suke_timer.conf"
else
    echo "Keeping existing config at ${CONFIG_DIR}/S4suke_timer.conf"
fi

echo "Installed S4suke_timer -> ${TARGET_BIN}/S4suke_timer"
echo "Run 'S4suke_timer --help' to get started!"
