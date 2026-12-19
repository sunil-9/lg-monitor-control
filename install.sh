#!/bin/bash
# Installs Monitor Control and everything it needs on Ubuntu 22.04+ or Debian 12+.
# Safe to run again: it only adds what is missing.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

packages=(python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 ddcutil i2c-tools)
user=${SUDO_USER:-$(id -un)}
as_root() { if [ "$(id -u)" = 0 ]; then "$@"; else sudo "$@"; fi; }
installed() { [ "$(dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null)" = installed ]; }

if ! command -v apt-get >/dev/null || ! command -v dpkg-deb >/dev/null; then
    echo "This script needs Ubuntu, Debian or another system that uses apt." >&2
    exit 1
fi

echo "Checking the tools it needs:"
missing=()
for package in "${packages[@]}"; do
    if installed "$package"; then echo "  found    $package"
    else echo "  missing  $package"; missing+=("$package"); fi
done
if [ ${#missing[@]} -gt 0 ]; then
    echo "Installing: ${missing[*]}"
    as_root apt-get update -q
    if ! as_root apt-get install -y "${missing[@]}"; then
        echo "Could not install them. Ubuntu 22.04 or Debian 12 is the oldest that works." >&2
        exit 1
    fi
fi

echo "Building and installing the app:"
./build-deb.sh
deb=$(readlink -f dist/lg-monitor-control_*_all.deb)
as_root apt-get install -y --reinstall --allow-downgrades "$deb"

echo "Setting up access to the monitor:"
if [ ! -e /dev/i2c-0 ] && ! ls /dev/i2c-* >/dev/null 2>&1; then
    as_root modprobe i2c-dev || true
fi
if [ ! -e /etc/modules-load.d/i2c-dev.conf ]; then
    echo i2c-dev | as_root tee /etc/modules-load.d/i2c-dev.conf >/dev/null
fi
getent group i2c >/dev/null || as_root groupadd --system i2c
relogin=no
if [ "$user" != root ] && ! id -nG "$user" | tr ' ' '\n' | grep -qx i2c; then
    as_root usermod -aG i2c "$user"
    relogin=yes
fi

echo
echo "Installed. Open Monitor Control from the apps menu."
if [ $relogin = yes ]; then
    echo "Restart the computer first, so $user's new access to the monitor takes effect."
elif ! ddcutil detect --terse 2>/dev/null | grep -q '^Display'; then
    echo "No monitor answered yet. Turn on DDC/CI in the monitor's own menu."
fi
