#!/bin/sh
# Builds dist/lg-monitor-control_<version>_all.deb
set -eu
cd "$(dirname "$0")"
version=1.3.0
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
install -Dm644 -t "$root/usr/share/lg-monitor-control" src/*.py
install -Dm644 -t "$root/usr/share/applications" data/io.github.lg_monitor_control.desktop
install -Dm644 -t "$root/usr/share/icons/hicolor/scalable/apps" data/io.github.lg_monitor_control.svg
install -Dm644 -t "$root/usr/share/gnome-shell/extensions/lg-monitor-control@sunil-9.github.io" extension/*
install -d "$root/usr/bin" "$root/DEBIAN"
printf '#!/bin/sh\nexec /usr/bin/python3 /usr/share/lg-monitor-control/main.py "$@"\n' > "$root/usr/bin/lg-monitor-control"
chmod 755 "$root/usr/bin/lg-monitor-control"
cat > "$root/DEBIAN/control" <<CONTROL
Package: lg-monitor-control
Version: $version
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.8), python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1, ddcutil (>= 1.2), i2c-tools
Maintainer: Local build <root@localhost>
Description: Control an LG monitor from the desktop
 Changes picture mode, brightness, contrast, sharpness, response time, black
 stabilizer, volume, colour and input of an LG UltraGear monitor over DDC/CI,
 from a window or the command line.
CONTROL
mkdir -p dist
rm -f dist/lg-monitor-control_*_all.deb
dpkg-deb --root-owner-group --build "$root" "dist/lg-monitor-control_${version}_all.deb"
