#!/usr/bin/env bash
set -Eeuo pipefail
. /opt/nrpe/scripts/icinga-el-platform.sh
[[ "$el_platform$el_major" == oraclelinux8 ]]
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
spec=/opt/nrpe/packaging/icinga-go-toolset.spec
version="$(rpmspec -q --srpm --qf '%{VERSION}' "$spec")"
archive="go$version.src.tar.gz"
digest=72b8bac669666b1a72706f0703babf8936f316183afd4cdc479adb2a59b34779
mkdir -p "$work/SOURCES"
curl -fsSL --retry 3 --proto '=https' --proto-redir '=https' \
    "https://go.dev/dl/$archive" -o "$work/SOURCES/$archive"
printf '%s  %s\n' "$digest" "$work/SOURCES/$archive" | sha256sum --strict -c
cp /opt/nrpe/packaging/BUILD-RECIPE-MIT.txt "$work/SOURCES/"
rpmbuild -ba --define "_topdir $work" --define 'dist .el8' "$spec"
binary="$work/RPMS/x86_64/icinga-go-toolset-$version-1.nrpecustom.el8.x86_64.rpm"
source="$(rpm -qp --qf '%{SOURCERPM}' "$binary")"
dnf -y install "$binary"
icinga-go version
mkdir -p /opt/nrpe/go-toolchain/licenses
cp "$binary" "$work/SRPMS/$source" /opt/nrpe/go-toolchain/
cp -a /usr/share/licenses/icinga-go-toolset/. /opt/nrpe/go-toolchain/licenses/
printf 'Go source: https://go.dev/dl/%s\nSHA-256: %s\nBootstrap: %s\n' \
    "$archive" "$digest" "$(go version)" > /opt/nrpe/go-toolchain/source-manifest.txt
