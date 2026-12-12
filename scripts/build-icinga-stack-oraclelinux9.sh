#!/usr/bin/env bash
set -Eeuo pipefail
. /opt/nrpe/scripts/icinga-el-platform.sh
shopt -s nullglob
packaging=/opt/nrpe/packaging
base=https://packages.icinga.com/fedora/44/release/src
fingerprint=DD3AF6198ED000B4C0B73956CC116F55AA7F2382
curl_options=(-fsSL --retry 3 --connect-timeout 15 --proto '=https' --proto-redir '=https')
target=icinga-stack-$el_platform$el_major
destination=/output/$target
lock=/output/.$target.lock
if (( $# > 1 )) || [[ "${1:-}" != "" && "${1:-}" != --rebuild ]]; then
    printf 'Usage: %s [--rebuild]\n' "$target" >&2
    exit 2
fi
if ! mkdir "$lock"; then
    echo 'Another Icinga stack build holds the output lock. Check the active builder.' >&2
    exit 1
fi
work=''
stage=''
cleanup() {
    if [[ -n "$work" ]]; then rm -rf -- "$work"; fi
    if [[ -n "$stage" ]]; then rm -rf -- "$stage"; fi
    rmdir "$lock"
}
trap cleanup EXIT
if [[ -e "$destination" && "${1:-}" != --rebuild ]]; then
    echo 'Stack artifacts already exist. Pass --rebuild to replace them.' >&2
    exit 1
fi
work="$(mktemp -d)"
stage="$(mktemp -d "/output/.$target-stage.XXXXXXXX")"
chmod 0755 "$stage"
mkdir "$stage/licenses"
mkdir -m 0700 "$work/keys"
rpmdb="$work/rpmdb"
manifest="$stage/source-manifest.txt"
go_command=go
if [[ "$el_major" == 8 ]]; then
    go_command=icinga-go
    cp -a /opt/nrpe/go-toolchain "$stage/toolchain"
fi

(
    mkdir "$work/core"
    cp -a /core/. "$work/core/"
    cd "$work/core"
    sha256sum --strict -c SHA256SUMS
    core=(icinga2-*.el"$el_major".x86_64.rpm)
    core_sources=(icinga2-*.el"$el_major".src.rpm)
    (( ${#core[@]} == 1 && ${#core_sources[@]} == 1 ))
    [[ "$(rpm -qp --qf '%{SOURCERPM}' "${core[0]}")" == "${core_sources[0]}" ]]
    cp -- "${core[0]}" "${core_sources[0]}" "$stage/"
    cp -a licenses "$stage/licenses/icinga2"
    cp source-manifest.txt "$stage/icinga2-source-manifest.txt"
)
curl "${curl_options[@]}" https://packages.icinga.com/icinga.key -o "$work/icinga.key"
gpg --no-options --homedir "$work/keys" --batch --with-colons --show-keys "$work/icinga.key" > "$work/key-info"
[[ "$(awk -F: '$1=="pub"{primary=1} $1=="fpr" && primary {print $10; primary=0}' "$work/key-info")" == "$fingerprint" ]]
rpmkeys --dbpath "$rpmdb" --import "$work/icinga.key"
printf 'Signing key: %s\nBuild toolchain: %s\n' "$fingerprint" "$("$go_command" version)" > "$manifest"

build_rpm() {
    local package=$1 topdir=$2
    local binaries sources binary source
    cp "$packaging/BUILD-RECIPE-MIT.txt" "$topdir/SOURCES/"
    rpmbuild -ba --define "_topdir $topdir" --define "dist .el$el_major" \
        --define 'debug_package %{nil}' "$packaging/$package.spec"
    binaries=("$topdir"/RPMS/*/*.rpm)
    sources=("$topdir"/SRPMS/*.src.rpm)
    (( ${#binaries[@]} == 1 && ${#sources[@]} == 1 ))
    binary=${binaries[0]}
    source=${sources[0]}
    [[ "$(rpm -qp --qf '%{NAME} %{SOURCERPM}' "$binary")" == "$package ${source##*/}" ]]
    [[ "$(rpm -qp --qf '%{NAME} %{SOURCEPACKAGE}' "$source")" == "$package 1" ]]
    cp "$binary" "$source" "$stage/"
    mkdir -p "$work/licenses-$package"
    (
        cd "$work/licenses-$package"
        rpm2cpio "$binary" | cpio -id --quiet './usr/share/licenses/*'
        cp -a "usr/share/licenses/$package" "$stage/licenses/"
    )
}

while read -r digest path; do
    package=${path%/*}
    source=${path##*/}
    url="$base/$path"
    topdir="$work/$package"
    mkdir -p "$topdir/SOURCES"
    curl "${curl_options[@]}" "$url" -o "$topdir/$source"
    printf '%s  %s\n' "$digest" "$topdir/$source" | sha256sum --strict -c
    LC_ALL=C rpmkeys --dbpath "$rpmdb" --checksig --verbose "$topdir/$source" | tee "$topdir/signature.txt"
    grep -Eq ' Signature, key ID [[:xdigit:]]+: OK$' "$topdir/signature.txt"
    version="$(rpmspec -q --srpm --qf '%{VERSION}' "$packaging/$package.spec")"
    [[ "$(rpm --dbpath "$rpmdb" -qp --qf '%{NAME} %{VERSION} %{SOURCEPACKAGE}' "$topdir/$source")" == "$package $version 1" ]]
    archive="$package-$version.tgz"
    (
        cd "$topdir/SOURCES"
        rpm2cpio "$topdir/$source" | cpio -id --quiet "$archive"
    )
    source_sha="$(sha256sum < "$topdir/SOURCES/$archive")"
    printf '\n%s %s\nUpstream SRPM: %s\nSRPM SHA-256: %s\nSource archive SHA-256: %s\n' \
        "$package" "$version" "$url" "$digest" "${source_sha%% *}" >> "$manifest"
    case "$package" in
        icingadb)
            tar -C "$topdir" -xzf "$topdir/SOURCES/$archive"
            (
                cd "$topdir/$package-$version"
                export GOTOOLCHAIN=local
                cp go.mod go.sum "$topdir/"
                "$go_command" mod vendor
                "$go_command" mod verify
                cmp go.mod "$topdir/go.mod"
                cmp go.sum "$topdir/go.sum"
                tar -czf "$topdir/SOURCES/$package-$version-vendor.tar.gz" vendor
            )
            vendor_sha="$(sha256sum < "$topdir/SOURCES/$package-$version-vendor.tar.gz")"
            printf 'Go vendor archive SHA-256: %s\n' "${vendor_sha%% *}" >> "$manifest"
            cp "$packaging/icingadb.service" "$topdir/SOURCES/"
            ;;
        icingaweb2)
            cp "$packaging/icingacli" "$packaging/icingaweb2.conf" "$topdir/SOURCES/"
            ;;
    esac
    build_rpm "$package" "$topdir"
done < "$packaging/sources.sha256"

mkdir -p "$work/meta/SOURCES"
cp "$packaging/STACK-NOTICE.md" "$work/meta/SOURCES/"
build_rpm icinga-stack "$work/meta"
(
    cd "$stage"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum | sed 's#  \./#  #' > SHA256SUMS
    sha256sum --strict -c SHA256SUMS > /dev/null
)
python3 - "$stage" "$destination" <<'PY'
from pathlib import Path
import os
import shutil
import sys

stage, destination = map(Path, sys.argv[1:])
backup = stage.with_name(stage.name + '-previous')
if destination.exists():
    os.replace(destination, backup)
try:
    os.replace(stage, destination)
except BaseException:
    if backup.exists():
        os.replace(backup, destination)
    raise
if backup.exists():
    shutil.rmtree(backup)
PY
printf 'PASS: complete %s RPM/SRPM set and notices exported\n' "$target"
