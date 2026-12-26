#!/bin/sh
set -eu
APP_DIR="$HOME/.local/share/abook-nfo"
BIN_DIR="$HOME/.local/bin"
SCRIPT="abook.py"
VENV_DIR="$APP_DIR/venv"

if [ -d "$VENV_DIR" ]; then
    "$VENV_DIR/bin/python" "$APP_DIR/$SCRIPT" uninstall || true
elif [ -f "$APP_DIR/$SCRIPT" ]; then
    python3 "$APP_DIR/$SCRIPT" uninstall || true
fi

rm -f "$BIN_DIR/abook"
rm -rf "$APP_DIR"
rm -rf "$VENV_DIR"
printf 'abook NFO Generator removed.\n'
printf 'Saved settings were retained in the abook folder under your XDG config directory.\n'
