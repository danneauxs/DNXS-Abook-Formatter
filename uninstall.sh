#!/bin/sh
set -eu
APP_DIR="${HOME:?}/.local/share/abook-nfo"
BIN_DIR="$HOME/.local/bin"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/abook"
RECEIPT_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/abook-nfo-install"

DEFAULT_CONFIG_DIR="$HOME/.config/abook"
CONFIG_REGISTRY="$HOME/.local/state/abook-nfo-install/config-paths"

purge=false
legacy=false
legacy_manager=""
legacy_packages=""
case "${1:-}" in
    --purge) purge=true ;;
    --purge-legacy) purge=true; legacy=true ;;
    "")
        if [ -t 0 ]; then
            printf 'Remove app only [A], purge [P], purge with legacy package selection [L], or cancel [C]? [A] '
            IFS= read -r action || exit 1
            case "$action" in
                p|P) purge=true ;;
                l|L) purge=true; legacy=true ;;
                c|C) exit 0 ;;
                a|A|"") ;;
                *) printf 'Uninstall canceled.\n'; exit 1 ;;
            esac
        fi ;;
    *) printf 'Usage: %s [--purge|--purge-legacy]\n' "$0" >&2; exit 1 ;;
esac
if [ "$#" -gt 1 ]; then
    printf 'Usage: %s [--purge|--purge-legacy]\n' "$0" >&2
    exit 1
fi

package_present() {
    case "$1" in
        apt-get) dpkg-query -W "$2" >/dev/null 2>&1 ;;
        dnf) rpm -q "$2" >/dev/null 2>&1 ;;
        pacman) pacman -Q "$2" >/dev/null 2>&1 ;;
    esac
}

choose_legacy_packages() {
    if command -v apt-get >/dev/null 2>&1; then
        legacy_manager=apt-get
        set -- python3-tk rar par2 nodejs npm
    elif command -v dnf >/dev/null 2>&1; then
        legacy_manager=dnf
        set -- python3-tkinter rar par2cmdline nodejs npm
    elif command -v pacman >/dev/null 2>&1; then
        legacy_manager=pacman
        set -- tk rar par2cmdline nodejs npm
    else
        printf '\nNo supported system package manager for legacy selection.\n'
        return 0
    fi

    printf '\nSelect packages that the older abook install added to this VM.\n'
    for candidate do
        package_present "$legacy_manager" "$candidate" || continue
        if [ -s "$RECEIPT_DIR/$legacy_manager" ] &&
           grep -Fxq -- "$candidate" "$RECEIPT_DIR/$legacy_manager"; then
            continue
        fi
        printf 'Remove %s? [y/N] ' "$candidate"
        IFS= read -r choice || exit 1
        case "$choice" in
            y|Y|yes|Yes|YES) legacy_packages="$legacy_packages$candidate
" ;;
        esac
    done
}

read_receipts() {
    for base in "$RECEIPT_DIR" "$HOME/.local/state/abook-nfo-install"; do
        if [ -s "$base/$1" ]; then
            cat "$base/$1" || return 1
        fi
        [ "$base" != "$HOME/.local/state/abook-nfo-install" ] || break
    done
}

config_paths() {
    printf '%s\n' "$CONFIG_DIR" "$DEFAULT_CONFIG_DIR"
    if [ -f "$CONFIG_REGISTRY" ]; then
        cat "$CONFIG_REGISTRY" || return 1
    fi
}

purge_config() {
    while IFS= read -r path; do
        case "$path" in
            /*/abook) ;;
            *) printf 'Refusing unexpected config path: %s\n' "$path" >&2; return 1 ;;
        esac
        rm -rf -- "$path" || return 1
        if [ -e "$path" ] || [ -L "$path" ]; then
            printf 'Could not remove %s\n' "$path" >&2
            return 1
        fi
    done <<EOF_CONFIGS
$configs
EOF_CONFIGS
}

remove_system_packages() {
    manager=$1
    receipt="$RECEIPT_DIR/$manager"
    packages=$(read_receipts "$manager") || return 1
    if [ "$manager" = "$legacy_manager" ] && [ -n "$legacy_packages" ]; then
        packages=$(printf '%s\n%s' "$packages" "$legacy_packages" | LC_ALL=C sort -u) || return 1
    fi
    [ -n "$packages" ] || return 0
    packages=$(printf '%s\n' "$packages" | LC_ALL=C sort -u) || return 1
    case "$manager" in
        apt-get) query=dpkg-query ;;
        dnf) query=rpm ;;
        pacman) query=pacman ;;
    esac
    if ! command -v "$query" >/dev/null 2>&1; then
        printf 'Cannot check system packages without %s.\n' "$query" >&2
        return 1
    fi
    set --
    while IFS= read -r package; do
        case "$package" in
            "") continue ;;
            -*|*[!a-zA-Z0-9._+:-]*)
                printf 'Invalid package name in %s.\n' "$receipt" >&2
                return 1 ;;
        esac
        package_present "$manager" "$package" || continue
        set -- "$@" "$package"
    done <<EOF_PACKAGES
$packages
EOF_PACKAGES
    if [ "$#" -eq 0 ]; then
        return 0
    fi
    # Remove only named packages. Do not cascade or autoremove other packages.
    case "$manager" in
        apt-get) sudo dpkg --purge -- "$@" ;;
        dnf) sudo rpm -e -- "$@" ;;
        pacman) sudo pacman -R -- "$@" ;;
    esac
}

if "$purge"; then
    [ -t 0 ] || { printf 'Purge requires an interactive terminal.\n' >&2; exit 1; }
    for path in "$CONFIG_DIR" "$RECEIPT_DIR"; do
        case "$path" in
            /*) ;;
            *) printf 'Purge requires absolute XDG config and state paths.\n' >&2; exit 1 ;;
        esac
    done
    if "$legacy"; then
        choose_legacy_packages
    fi
    configs=$(config_paths)
    configs=$(printf '%s\n' "$configs" | LC_ALL=C sort -u)
    printf '\nRemove the installed app and permanently delete settings, credentials, queue, and default staging files in:\n%s\n' "$configs"
    recorded=false
    for manager in apt-get dnf pacman; do
        packages=$(read_receipts "$manager")
        if [ -n "$packages" ]; then
            recorded=true
            printf '\nSystem packages recorded for removal (%s):\n%s\n' "$manager" "$packages"
        fi
    done
    if [ -n "$legacy_packages" ]; then
        printf '\nAdditional packages selected for removal (%s):\n%s' "$legacy_manager" "$legacy_packages"
    elif ! "$recorded"; then
        printf '\nNo system packages selected for removal.\n'
    fi
    printf '\nType PURGE to continue: '
    IFS= read -r answer || exit 1
    if [ "$answer" != PURGE ]; then
        printf 'Uninstall canceled.\n'
        exit 1
    fi
    # Reset user data even if the package manager later refuses a removal.
    purge_config || exit 1
fi

rm -f -- "$BIN_DIR/abook" \
    "$HOME/.local/share/applications/abook-nfo.desktop" \
    "$HOME/.local/share/nautilus/scripts/Generate abook NFO" \
    "$HOME/.local/share/kservices5/ServiceMenus/abook-nfo.desktop"
rm -rf -- "$APP_DIR"
if "$purge"; then
    rm -f -- "$CONFIG_REGISTRY"
    printf 'Abook app and settings removed. First-run setup has been reset.\n'
    packages_failed=false
    for manager in apt-get dnf pacman; do
        if ! remove_system_packages "$manager"; then
            packages_failed=true
            printf 'Could not remove all %s packages. Package receipts kept for retry.\n' "$manager" >&2
        fi
    done
    if "$packages_failed"; then
        exit 1
    fi
    rm -rf -- "$RECEIPT_DIR" "$HOME/.local/state/abook-nfo-install"
    printf 'Recorded system packages purged.\n'
else
    printf 'Abook removed. Saved settings and system package receipts were retained.\n'
fi
