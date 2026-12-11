#!/usr/bin/env bash
set -Eeuo pipefail
. /etc/os-release
oracle_major=${VERSION_ID%%.*}
[[ "$ID" == ol && "$oracle_major" =~ ^(9|10)$ && "$(uname -m)" == x86_64 ]]

release=1.nrpecustom.el$oracle_major
destination=/output/icinga2-oraclelinux$oracle_major
release_api=https://api.github.com/repos/Icinga/icinga2/releases/latest
source_index=https://packages.icinga.com/fedora/44/release/src/icinga2/
curl_options=(-fsSL --retry 3 --connect-timeout 15 --proto '=https' --proto-redir '=https')
fingerprint=DD3AF6198ED000B4C0B73956CC116F55AA7F2382
work="$(mktemp -d)"
stage=''
trap 'rm -rf -- "$work"; if [[ -n "$stage" ]]; then rm -rf -- "$stage"; fi' EXIT
cd "$work"
mkdir -p rpm/SOURCES keys rpmdb
chmod 700 keys
curl "${curl_options[@]}" "$release_api" -o latest-release.json
curl "${curl_options[@]}" "$source_index" -o source-index.html
selection="$(python3 /opt/nrpe/scripts/select_icinga_source.py latest-release.json source-index.html fc44)"
read -r version upstream_release upstream <<< "$selection"
url="$source_index$upstream"
curl "${curl_options[@]}" "$url" -o "$upstream"
curl "${curl_options[@]}" https://packages.icinga.com/icinga.key -o icinga.key
gpg --no-options --homedir "$work/keys" --batch --with-colons --show-keys icinga.key > key-info
[[ "$(awk -F: '$1 == "pub" { primary=1 } $1 == "fpr" && primary { print $10; primary=0 }' key-info)" == "$fingerprint" ]]
rpmkeys --dbpath "$work/rpmdb" --import icinga.key
LC_ALL=C rpmkeys --dbpath "$work/rpmdb" --checksig --verbose "$upstream" | tee signature.txt
# RPM can report valid digests for an unsigned package. Require a verified signature.
grep -Eq ' Signature, key ID [[:xdigit:]]+: OK$' signature.txt
[[ "$(rpm -qp --qf '%{NAME} %{VERSION} %{RELEASE} %{SOURCEPACKAGE}' "$upstream")" == "icinga2 $version $upstream_release 1" ]]
upstream_sha="$(sha256sum < "$upstream")"
archive="icinga2-$version.tgz"
(
    cd rpm/SOURCES
    rpm2cpio "$work/$upstream" | cpio -id --quiet "$archive"
)
source_sha="$(sha256sum < "rpm/SOURCES/$archive")"
cp /opt/nrpe/packaging/{NOTICE.md,BUILD-RECIPE-MIT.txt,LGPL-2.1.txt} rpm/SOURCES/
if [[ "$oracle_major" == 10 ]]; then
    sed -i '1s/ 9$//' rpm/SOURCES/NOTICE.md
fi
sed "s/^Version: @VERSION@$/Version: $version/" /opt/nrpe/packaging/icinga2.spec > icinga2.spec
rpmbuild -ba --define "_topdir $work/rpm" --define "dist .el$oracle_major" \
    --define 'debug_package %{nil}' icinga2.spec

binary="icinga2-$version-$release.x86_64.rpm"
source="icinga2-$version-$release.src.rpm"
[[ "$(rpm -qp --qf '%{NAME} %{VERSION} %{RELEASE} %{ARCH} %{SOURCERPM}' "rpm/RPMS/x86_64/$binary")" == "icinga2 $version $release x86_64 $source" ]]
[[ "$(rpm -qp --qf '%{NAME} %{VERSION} %{RELEASE}' "rpm/SRPMS/$source")" == "icinga2 $version $release" ]]
stage="$(mktemp -d "/output/.icinga2-oraclelinux$oracle_major-stage.XXXXXXXX")"
chmod 755 "$stage"
mkdir "$stage/licenses"
cp "rpm/RPMS/x86_64/$binary" "rpm/SRPMS/$source" "$stage/"
(
    cd "$stage/licenses"
    rpm2cpio "$stage/$binary" | cpio -id --quiet './usr/share/licenses/icinga2/*'
)
mv "$stage/licenses/usr/share/licenses/icinga2/"* "$stage/licenses/"
rmdir "$stage/licenses/usr/share/licenses/icinga2" "$stage/licenses/usr/share/licenses" "$stage/licenses/usr/share" "$stage/licenses/usr"
printf 'Upstream release: %s\nUpstream source RPM: %s\nSHA-256: %s\nSource archive SHA-256: %s\nSigning key: %s\n' \
    "https://github.com/Icinga/icinga2/releases/tag/v$version" "$url" "${upstream_sha%% *}" "${source_sha%% *}" "$fingerprint" > "$stage/source-manifest.txt"
(
    cd "$stage"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum | sed 's#  \./#  #' > SHA256SUMS
)
python3 - "$stage" "$destination" <<'PYCODE'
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
