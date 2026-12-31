#!/bin/sh
# Installs VYRE for the current user, or a newer VYRE over the one that is there.
#
#   ./install.sh            asks before it changes anything outside VYRE itself
#   ./install.sh --yes      answers yes to every question
#   ./install.sh --remove   removes VYRE and keeps your profile
set -eu

cd "$(dirname "$0")"
bin="$HOME/.local/bin"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
apps="$data/applications"
icons="$data/icons/hicolor/256x256/apps"
profile=/etc/apparmor.d/vyre
yes=no

ask() {
    [ "$yes" = yes ] && return 0
    [ -t 0 ] || return 1
    printf '%s [y/N] ' "$1"
    read -r answer
    case "$answer" in [yYjJ]*) return 0 ;; *) return 1 ;; esac
}

# True when vyre.apparmor fits the place where VYRE is. AppArmor looks at the real path.
covered() {
    real="$(readlink -f "$bin/vyre")"
    case "$real" in
        /home/*/.local/bin/vyre) name="${real#/home/}"; name="${name%/.local/bin/vyre}"; case "$name" in */*) return 1 ;; esac ;;
        *) return 1 ;;
    esac
}

refresh() {
    if command -v update-desktop-database >/dev/null; then update-desktop-database -q "$apps" || true; fi
    # A cache that was not there before would hide icons that other programs add later.
    if [ -f "$data/icons/hicolor/icon-theme.cache" ] && command -v gtk-update-icon-cache >/dev/null; then
        gtk-update-icon-cache -qtf "$data/icons/hicolor" || true
    else
        touch -c "$data/icons/hicolor" || true
    fi
}

if [ "$(id -u)" = 0 ]; then
    echo "Run this as yourself and not as root. VYRE is installed for one user." >&2
    exit 1
fi
case "${1:-}" in
    "") ;;
    --yes) yes=yes ;;
    --remove)
        rm -f "$bin/vyre" "$apps/vyre.desktop" "$icons/vyre.png"
        refresh
        echo "VYRE is removed. Your profile is still in $data/vyre."
        if [ -e "$profile" ]; then echo "The sandbox profile is left. To remove it: sudo rm $profile"; fi
        exit 0 ;;
    *) echo "Use ./install.sh, ./install.sh --yes or ./install.sh --remove" >&2; exit 2 ;;
esac

case "$(uname -m)" in
    x86_64) if ! grep -qw avx2 /proc/cpuinfo; then echo "This VYRE needs a processor with AVX2." >&2; exit 1; fi ;;
esac
missing="$(LC_ALL=C ldd ./vyre 2>&1 | grep -E 'not found|not a dynamic|cannot execute' || true)"
if [ -n "$missing" ]; then
    printf '%s\n\n' "$missing" >&2
    echo "VYRE cannot start here. Install these first, and check that the archive is made for this processor:" >&2
    echo "  Ubuntu, Debian: sudo apt install libwebkit2gtk-4.1-0 gstreamer1.0-plugins-good bubblewrap xdg-dbus-proxy" >&2
    echo "  Fedora:         sudo dnf install webkit2gtk4.1 gstreamer1-plugins-good bubblewrap xdg-dbus-proxy" >&2
    exit 1
fi

mkdir -p "$bin" "$apps" "$icons"
# A program that runs cannot be written over, but it can be replaced.
cp vyre "$bin/.vyre.new"
chmod 755 "$bin/.vyre.new"
mv -f "$bin/.vyre.new" "$bin/vyre"
cp vyre.png "$icons/vyre.png"
# The menu does not always look in ~/.local/bin, so it gets the whole path when that can be written in its file.
case "$bin" in
    *[\\\"\`\$%\&\|]*) start=vyre ;;
    *" "*) start="\"$bin/vyre\"" ;;
    *) start="$bin/vyre" ;;
esac
sed "s|^Exec=vyre|Exec=$start|" vyre.desktop > "$apps/vyre.desktop"
chmod 644 "$icons/vyre.png" "$apps/vyre.desktop"
refresh
echo "VYRE is installed. Find it in the menu, or start it with $bin/vyre"

for need in bwrap xdg-dbus-proxy; do
    if ! command -v "$need" >/dev/null; then echo "The sandbox for web pages needs bubblewrap and xdg-dbus-proxy. $need is missing."; fi
done
if [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)" = 1 ] && ! cmp -s vyre.apparmor "$profile"; then
    echo
    echo "This system keeps VYRE from putting web pages in a sandbox. A profile for VYRE gives it that right."
    if ! covered; then
        echo "The profile only fits /home/<name>/.local/bin/vyre, and VYRE is in $(readlink -f "$bin/vyre")."
        echo "The quick start shows how to change the profile. Until then, web pages run without the sandbox."
    elif ask "Install the profile in $profile? This needs sudo."; then
        # The profile is only kept when the system accepts it.
        if sudo apparmor_parser -r vyre.apparmor && sudo install -m644 vyre.apparmor "$profile"; then
            echo "The sandbox is on the next time VYRE starts."
        else
            echo "The profile could not be turned on. VYRE works, but web pages run without the sandbox."
            echo "The quick start shows how to do it later."
        fi
    else
        echo "Skipped. The quick start shows how to do it later."
    fi
fi
if command -v xdg-settings >/dev/null && [ "$(xdg-settings get default-web-browser 2>/dev/null || true)" != vyre.desktop ]; then
    echo
    if ask "Use VYRE as your default browser?"; then
        if xdg-settings set default-web-browser vyre.desktop; then echo "VYRE is your default browser."
        else echo "Your desktop did not accept it. Choose VYRE in its settings instead."; fi
    fi
fi
