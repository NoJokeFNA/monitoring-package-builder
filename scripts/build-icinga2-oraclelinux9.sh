#!/usr/bin/env bash
set -Eeuo pipefail
. /etc/os-release
[[ "$ID" == ol && "${VERSION_ID%%.*}" == 9 && "$(uname -m)" == x86_64 ]]

version=2.16.7
release=1.nrpecustom.el9
upstream="icinga2-$version-1.fc44.src.rpm"
url="https://packages.icinga.com/fedora/44/release/src/icinga2/$upstream"
upstream_sha=abf534817f84a5c27d141fa35a2a788469a51bebbf4ddc10714c33eb6a365dd1
source_sha=72821d4ccd2f79df5c0af41994cc92c958dda62c89e97dc32693c8497b576ecb
fingerprint=DD3AF6198ED000B4C0B73956CC116F55AA7F2382
work="$(mktemp -d)"
stage=''
trap 'rm -rf -- "$work"; if [[ -n "$stage" ]]; then rm -rf -- "$stage"; fi' EXIT
cd "$work"
mkdir -p rpm/SOURCES keys rpmdb
chmod 700 keys
curl -fsSL --retry 3 "$url" -o "$upstream"
printf '%s  %s\n' "${upstream_sha,,}" "$upstream" | sha256sum -c
curl -fsSL --retry 3 https://packages.icinga.com/icinga.key -o icinga.key
gpg --no-options --homedir "$work/keys" --batch --with-colons --show-keys icinga.key > key-info
[[ "$(awk -F: '$1 == "fpr" { print $10; exit }' key-info)" == "$fingerprint" ]]
rpmkeys --dbpath "$work/rpmdb" --import icinga.key
rpmkeys --dbpath "$work/rpmdb" --checksig --verbose "$upstream"
(
    cd rpm/SOURCES
    rpm2cpio "$work/$upstream" | cpio -id --quiet "icinga2-$version.tgz"
    printf '%s  %s\n' "$source_sha" "icinga2-$version.tgz" | sha256sum -c
)
cp /opt/nrpe/packaging/{NOTICE.md,BUILD-RECIPE-MIT.txt,LGPL-2.1.txt} rpm/SOURCES/
rpmbuild -ba --define "_topdir $work/rpm" --define 'dist .el9' \
    --define 'debug_package %{nil}' /opt/nrpe/packaging/icinga2.spec

binary="icinga2-$version-$release.x86_64.rpm"
source="icinga2-$version-$release.src.rpm"
[[ "$(rpm -qp --qf '%{NAME} %{VERSION} %{RELEASE} %{ARCH} %{SOURCERPM}' "rpm/RPMS/x86_64/$binary")" == "icinga2 $version $release x86_64 $source" ]]
[[ "$(rpm -qp --qf '%{NAME} %{VERSION} %{RELEASE}' "rpm/SRPMS/$source")" == "icinga2 $version $release" ]]
stage="$(mktemp -d /output/.icinga2-oraclelinux9-stage.XXXXXXXX)"
chmod 755 "$stage"
mkdir "$stage/licenses"
cp "rpm/RPMS/x86_64/$binary" "rpm/SRPMS/$source" "$stage/"
(
    cd "$stage/licenses"
    rpm2cpio "$stage/$binary" | cpio -id --quiet './usr/share/licenses/icinga2/*'
)
mv "$stage/licenses/usr/share/licenses/icinga2/"* "$stage/licenses/"
rmdir "$stage/licenses/usr/share/licenses/icinga2" "$stage/licenses/usr/share/licenses" "$stage/licenses/usr/share" "$stage/licenses/usr"
printf 'Upstream source RPM: %s\nSHA-256: %s\nSource archive SHA-256: %s\nSigning key: %s\n' \
    "$url" "${upstream_sha,,}" "$source_sha" "$fingerprint" > "$stage/source-manifest.txt"
(
    cd "$stage"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum | sed 's#  \./#  #' > SHA256SUMS
)
python3 - "$stage" /output/icinga2-oraclelinux9 <<'PYCODE'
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
PYCODE
printf 'PASS: Icinga 2 %s RPM, source RPM and licenses exported\n' "$version"
