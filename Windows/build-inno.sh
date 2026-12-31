#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export_dir=$(dirname -- "$here")
: "${ABOOK_ISCC:?Set ABOOK_ISCC to the full Linux path of ISCC.exe}"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/payload/Windows" "$stage/payload/archives"
cp "$export_dir/abook.py" "$export_dir/requirements.txt" "$export_dir/USER-MANUAL.md" "$stage/payload/"
cp -R "$export_dir/themes" "$export_dir/userscripts" "$stage/payload/"
cp "$here/install.ps1" "$here/uninstall.ps1" "$here/Launch Abook.cmd" "$here/README.md" "$stage/payload/Windows/"
cp "$here/installer.iss" "$stage/"
python3 - "$here/install.ps1" "$stage/payload/archives" <<'PY'
import hashlib, os, re, shutil, sys, urllib.request
from pathlib import Path

source, destination = map(Path, sys.argv[1:])
assets = re.findall(r"File = '([^']+)'\s+Url = '([^']+)'\s+Hash = '([a-f0-9]+)'", source.read_text())
assert len(assets) == 1, "Only the Python runtime belongs in the installer payload"
cache = os.environ.get("ABOOK_ARCHIVES")
for name, url, checksum in assets:
    target = destination / name
    cached = Path(cache) / name if cache else None
    if cached and cached.is_file():
        shutil.copyfile(cached, target)
    else:
        with urllib.request.urlopen(url, timeout=60) as response, target.open("wb") as output:
            shutil.copyfileobj(response, output)
    with target.open("rb") as archive:
        assert hashlib.file_digest(archive, "sha256").hexdigest() == checksum, name
PY
cd "$stage"
wine "$ABOOK_ISCC" /Q installer.iss
cp "$stage/Output/Abook-DNXS-Setup-2.01.exe" "$export_dir/"
