#!/bin/sh
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON="$HERE/venv/bin/python"

if [ ! -x "$PYTHON" ]; then
    printf '%s\n' 'Create the folder environment first. From this folder, run:' \
        '  python3 -m venv --system-site-packages venv' \
        '  ./venv/bin/python -m pip install -r requirements.txt' >&2
    exit 1
fi

exec "$PYTHON" "$HERE/abook.py" "$@"
