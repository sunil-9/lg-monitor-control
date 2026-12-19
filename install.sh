#!/bin/bash
# Builds Monitor Control from this folder and installs it with everything it needs,
# on Ubuntu 22.04+ or Debian 12+.
# Safe to run again: it only adds what is missing.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

packages=(python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 ddcutil i2c-tools)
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

echo
echo "Installed. Open Monitor Control from the apps menu."
if ! ddcutil detect --terse 2>/dev/null | grep -q '^Display'; then
    echo "No monitor answered yet. Turn on DDC/CI in the monitor's own menu."
fi
