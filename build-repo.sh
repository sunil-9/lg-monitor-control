#!/bin/sh
# Makes a signed apt repository from dist/*.deb in the folder given.
# The signing key must be in gpg already.
set -eu
cd "$(dirname "$0")"
site=$1
mkdir -p "$site"
cp dist/lg-monitor-control_*_all.deb apt/lg-monitor-control.sources "$site"
cd "$site"
apt-ftparchive packages . > Packages
gzip -kf Packages
release=$(mktemp)
apt-ftparchive -o APT::FTPArchive::Release::Origin=lg-monitor-control \
    -o APT::FTPArchive::Release::Label="Monitor Control" release . > "$release"
gpg --batch --yes --clearsign -o InRelease "$release"
rm "$release"
