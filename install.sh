#!/bin/sh
set -eu

if [ "${1:-}" = --desktop ]; then
    result=0
    sh "$0" || result=$?
    if [ "$result" -ne 0 ]; then
        printf '\nInstaller stopped with exit status %s.\n' "$result" >&2
    fi
    printf '\nPress Enter to close this window. '
    IFS= read -r ignored || :
    exit "$result"
fi

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR="$HOME/.local/share/abook-nfo"
BIN_DIR="$HOME/.local/bin"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/abook"
RECEIPT_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/abook-nfo-install"
SCRIPT="abook.py"
USERSCRIPT="userscripts/abook-browser-import.user.js"
VENV_DIR="$APP_DIR/venv"
STAGING_DIR=""

fail() {
    printf 'Error: %s\n' "$1" >&2
    exit 1
}

confirm() {
    [ -t 0 ] || return 1
    printf '%s [y/N] ' "$1" >&2
    IFS= read -r answer || return 1
    case "$answer" in y|Y|yes|Yes|YES) return 0 ;; esac
    return 1
}

PACKAGE_MANAGER=""
if command -v apt-get >/dev/null 2>&1; then
    PACKAGE_MANAGER=apt-get
    TK_PACKAGE=python3-tk
    PAR2_PACKAGE=par2
elif command -v dnf >/dev/null 2>&1; then
    PACKAGE_MANAGER=dnf
    TK_PACKAGE=python3-tkinter
    PAR2_PACKAGE=par2cmdline
elif command -v pacman >/dev/null 2>&1; then
    PACKAGE_MANAGER=pacman
    TK_PACKAGE=tk
    PAR2_PACKAGE=par2cmdline
fi

package_inventory() {
    case "$PACKAGE_MANAGER" in
        apt-get)
            inventory=$(dpkg-query -W -f='${binary:Package} ${db:Status-Status}\n') || return 1
            printf '%s\n' "$inventory" | awk '$2 == "installed" {print $1}' ;;
        dnf) rpm -qa --qf '%{NAME}.%{ARCH}\n' ;;
        pacman) pacman -Qq ;;
    esac
}

offer_system_packages() (
    if [ -z "$PACKAGE_MANAGER" ] || ! command -v sudo >/dev/null 2>&1; then
        printf 'Install these packages manually: %s\n' "$*" >&2
        return 1
    fi
    case "$PACKAGE_MANAGER" in
        pacman) install_option=-S ;;
        *) install_option=install ;;
    esac
    confirm "Run sudo $PACKAGE_MANAGER $install_option $*?" || return 1
    # Keep receipts outside the app directory so a normal uninstall or failed install
    # can still be followed by a purge.
    mkdir -p -m 700 "$RECEIPT_DIR" || return 1
    snapshot=$(mktemp -d "$RECEIPT_DIR/.packages.XXXXXX") || return 1
    trap 'rm -rf -- "$snapshot"' EXIT
    package_inventory > "$snapshot/before" || return 1
    LC_ALL=C sort -u -o "$snapshot/before" "$snapshot/before" || return 1
    install_result=0
    sudo "$PACKAGE_MANAGER" "$install_option" "$@" || install_result=$?
    if ! package_inventory > "$snapshot/after" ||
       ! LC_ALL=C sort -u -o "$snapshot/after" "$snapshot/after" ||
       ! LC_ALL=C comm -13 "$snapshot/before" "$snapshot/after" > "$snapshot/added"; then
        printf 'Could not record the system package changes.\n' >&2
        return 1
    fi
    if [ -s "$snapshot/added" ]; then
        receipt="$RECEIPT_DIR/$PACKAGE_MANAGER"
        if [ -f "$receipt" ]; then
            LC_ALL=C sort -u "$receipt" "$snapshot/added" > "$snapshot/receipt" || return 1
        else
            cp "$snapshot/added" "$snapshot/receipt" || return 1
        fi
        mv -f -- "$snapshot/receipt" "$receipt" || return 1
    fi
    return "$install_result"
)

command -v python3 >/dev/null 2>&1 || fail "python3 is required. Install Python 3.8 or newer."
PYTHON=$(command -v python3)
"$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' \
    || fail "Python 3.8 or newer is required; found $($PYTHON --version 2>&1)."
NYUU_PREFIX="$APP_DIR/nyuu"
install_nyuu() {
    "$PYTHON" - "$NYUU_PREFIX/bin" <<'PY_NYUU'
"""Install the verified standalone Linux Nyuu executable atomically."""
import hashlib
import io
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

assets = {
    "x86_64": ("amd64", "bbea69ffaf1d8ed3465935157e3842fe7a38bade2703504879eb8bc7c0a83dff"),
    "aarch64": ("aarch64", "8a94f3f775996e4469736494074ac7663ff463748b0e302c2bc13d0ff4a88c0b"),
}
try:
    arch, checksum = assets[platform.machine()]
    url = f"https://github.com/animetosho/Nyuu/releases/download/v0.4.2/nyuu-v0.4.2-linux-{arch}.tar.xz"
    with urllib.request.urlopen(url, timeout=30) as response:
        download = response.read(20 * 1024 * 1024)
    if hashlib.sha256(download).hexdigest() != checksum:
        raise ValueError("Nyuu download failed checksum verification")
    destination = Path(sys.argv[1])
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as scratch:
        executable = Path(scratch) / "nyuu"
        with tarfile.open(fileobj=io.BytesIO(download), mode="r:xz") as archive:
            executable.write_bytes(archive.extractfile("nyuu").read())
        executable.chmod(0o755)
        subprocess.run([str(executable), "--version"], check=True, timeout=15)
        os.replace(executable, destination / "nyuu")
except KeyError:
    sys.exit("No bundled Nyuu download is configured for this Linux architecture.")
except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
    sys.exit("Nyuu setup failed: " + str(error))
PY_NYUU
}
if [ "${1:-}" = --install-nyuu ]; then
    install_nyuu
    printf 'Installed Nyuu: %s\n' "$NYUU_PREFIX/bin/nyuu"
    exit 0
fi
if ! "$PYTHON" -c 'import tkinter' >/dev/null 2>&1; then
    printf 'Tkinter is required by abook.py.\n' >&2
    printf '  Debian/Ubuntu: sudo apt install python3-tk python3-venv python3-pip\n' >&2
    printf '  Fedora:        sudo dnf install python3-tkinter python3-pip\n' >&2
    printf '  Arch:          sudo pacman -S tk python-pip\n' >&2
    if [ -n "$PACKAGE_MANAGER" ]; then
        offer_system_packages "$TK_PACKAGE" || fail "Install Tkinter and rerun this installer."
    fi
    "$PYTHON" -c 'import tkinter' >/dev/null 2>&1 ||
        fail "Tkinter is still unavailable to $PYTHON. Install Tkinter for that Python interpreter."
fi

# Probe venv support before copying files or replacing an installed environment.
STAGING_DIR=$(mktemp -d "${TMPDIR:-/tmp}/abook-install.XXXXXX")
trap 'if [ -n "$STAGING_DIR" ]; then rm -rf "$STAGING_DIR"; fi' EXIT HUP INT TERM
if ! "$PYTHON" -m venv "$STAGING_DIR/venv" >/dev/null 2>&1; then
    printf 'Error: Python venv support is required (often packaged as python3-venv).\n' >&2
    printf '  Debian/Ubuntu: sudo apt install python3-venv\n' >&2
    printf '  Fedora:        install the Python 3 venv support package for your release\n' >&2
    printf '  Arch:          Python venv support is included with python\n' >&2
    exit 1
fi
rm -rf "$STAGING_DIR/venv"

mkdir -p "$APP_DIR" "$BIN_DIR" "$CONFIG_DIR"
config_registry="$HOME/.local/state/abook-nfo-install/config-paths"
mkdir -p -m 700 "$(dirname -- "$config_registry")"
if ! grep -Fxq -- "$CONFIG_DIR" "$config_registry" 2>/dev/null; then
    printf '%s\n' "$CONFIG_DIR" >> "$config_registry"
fi

# Build in a sibling directory so a failed pip install leaves the existing app usable.
BUILD_DIR=$(mktemp -d "$APP_DIR/.venv-build.XXXXXX")
trap 'if [ -n "$BUILD_DIR" ]; then rm -rf "$BUILD_DIR"; fi; if [ -n "$STAGING_DIR" ]; then rm -rf "$STAGING_DIR"; fi' EXIT HUP INT TERM
BUILD_VENV="$BUILD_DIR/venv"
# pywebview's Linux backend needs system gi/WebKitGTK bindings.
"$PYTHON" -m venv --system-site-packages "$BUILD_VENV"
"$BUILD_VENV/bin/python" -m pip install --cache-dir "$APP_DIR/cache/pip" -r "$HERE/requirements.txt"

# Optional embedded-webview engine needs importable GTK 3 and WebKit2 bindings.
if ! "$BUILD_VENV/bin/python" -c "import gi; gi.require_version('Gtk', '3.0'); gi.require_version('WebKit2', '4.1'); from gi.repository import Gtk, WebKit2" 2>/dev/null; then
    printf '\nNOTE: Embedded webview engine needs GTK 3 and WebKitGTK 4.1.\n'
    printf '  Debian/Ubuntu: sudo apt install libwebkit2gtk-4.1-0 python3-gi gir1.2-webkit2-4.1\n'
    printf '  Fedora:        sudo dnf install webkitgtk4.1 python3-gobject\n'
    printf '  Arch:          sudo pacman -S webkitgtk-4.1 python-gobject\n'
    printf 'The clipboard fallback still works without it.\n'
fi

# Swap only after the new environment has been created and all packages installed.
OLD_VENV="$APP_DIR/venv.old.$$"
if [ -e "$VENV_DIR" ]; then
    mv "$VENV_DIR" "$OLD_VENV"
fi
if mv "$BUILD_VENV" "$VENV_DIR"; then
    rm -rf "$OLD_VENV"
else
    if [ -e "$OLD_VENV" ]; then mv "$OLD_VENV" "$VENV_DIR"; fi
    fail "Could not activate the new virtual environment."
fi
rm -rf "$BUILD_DIR"
BUILD_DIR=""

# Keep the app and browser-import asset together. Avoid copying onto itself on reinstall.
if [ "$HERE" != "$APP_DIR" ]; then
    mkdir -p "$APP_DIR/userscripts"
    cp "$HERE/$SCRIPT" "$APP_DIR/$SCRIPT"
    cp "$HERE/requirements.txt" "$APP_DIR/requirements.txt"
    cp "$HERE/README.txt" "$APP_DIR/README.txt"
    cp "$HERE/USER-MANUAL.md" "$APP_DIR/USER-MANUAL.md"
    cp "$HERE/$USERSCRIPT" "$APP_DIR/$USERSCRIPT"
fi

chmod +x "$APP_DIR/$SCRIPT"

cat > "$BIN_DIR/abook" <<EOF
#!/bin/sh
exec "$VENV_DIR/bin/python" "$APP_DIR/$SCRIPT" "\$@"
EOF

chmod +x "$BIN_DIR/abook"

"$VENV_DIR/bin/python" "$APP_DIR/$SCRIPT" install

printf '\nInstalled. Run: %s\n' "$BIN_DIR/abook"
printf 'Settings: %s\nLogs: %s\n' "$CONFIG_DIR" "$APP_DIR/log/abook.log"
printf 'Optional Tampermonkey userscript: %s\n' "$APP_DIR/$USERSCRIPT"
nyuu_ready() {
    if [ -x "$NYUU_PREFIX/bin/nyuu" ]; then
        PATH="$NYUU_PREFIX/bin:$PATH" "$NYUU_PREFIX/bin/nyuu" --help >/dev/null 2>&1
    else
        command -v nyuu >/dev/null 2>&1
    fi
}
if { ! command -v rar >/dev/null 2>&1 ||
     ! command -v par2 >/dev/null 2>&1 ||
     ! nyuu_ready; } &&
   confirm 'Set up missing optional Upload & Post tools?'; then
    if ! command -v rar >/dev/null 2>&1; then
        offer_system_packages rar ||
            printf 'RAR skipped or unavailable. Install the rar archiver from an available repository or from RARLAB.\n' >&2
    fi
    if ! command -v par2 >/dev/null 2>&1; then
        offer_system_packages "${PAR2_PACKAGE:-par2}" ||
            printf 'par2 skipped or unavailable. You can also configure ParPar in abook.\n' >&2
    fi
    if ! nyuu_ready &&
       confirm "Install standalone Nyuu into $NYUU_PREFIX?"; then
        if install_nyuu
        then
            printf 'Installed Nyuu: %s\n' "$NYUU_PREFIX/bin/nyuu"
        else
            printf 'Upload & Post still needs Nyuu. See https://github.com/animetosho/Nyuu/releases.\n' >&2
        fi
    fi
fi
missing_tools=""
for tool in rar par2 nyuu; do
    if [ "$tool" = nyuu ]; then
        nyuu_ready || missing_tools="$missing_tools $tool"
    elif ! command -v "$tool" >/dev/null 2>&1; then
        missing_tools="$missing_tools $tool"
    fi
done
if [ -n "$missing_tools" ]; then
    printf '\nUpload & Post tools still missing or unusable:%s\n' "$missing_tools" >&2
    printf 'To add them, rerun this installer in a terminal and accept the optional tools.\n' >&2
fi
printf 'See USER-MANUAL.md for setup and operating instructions.\n'
