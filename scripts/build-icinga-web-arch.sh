#!/usr/bin/env bash
set -Eeuo pipefail
. /etc/os-release
[[ "$ID" == arch && "$(uname -m)" == x86_64 ]]

destination=/output/icinga-web-arch
[[ ! -e "$destination" ]] || { echo "Output already exists: $destination" >&2; exit 1; }
work="$(mktemp -d)"
stage=''
trap 'rm -rf -- "$work"; if [[ -n "$stage" ]]; then rm -rf -- "$stage"; fi' EXIT
chmod 0755 "$work"
useradd -M -d "$work" -s /usr/bin/nologin icinga-builder
mirror=https://raw.githubusercontent.com/archlinux/aur
library_revision=ddc4ef73f9f061ff3a9c5cab692809cc9a5f577a
module_revision=a4c5c7eecce2fa22c44268c58bd261deeeba6f71

fetch_recipe() {
    local directory=$1 revision=$2
    shift 2
    mkdir "$work/$directory"
    local file
    for file in PKGBUILD "$@"; do
        curl -fsSL --retry 3 --proto '=https' --proto-redir '=https' \
            "$mirror/$revision/$file" -o "$work/$directory/$file"
    done
}

build_package() (
    cd "$work/$1"
    chown -R icinga-builder:icinga-builder .
    runuser -u icinga-builder -- makepkg --nodeps --noconfirm
    if [[ "$1" == fixed-* ]]; then
        runuser -u icinga-builder -- makepkg --nodeps --allsource --noconfirm
    fi
)

fetch_recipe old-library "$library_revision"
fetch_recipe fixed-library "$library_revision"
sed -i \
    -e 's/^pkgver=1\.2\.1$/pkgver=1.2.2/' \
    -e 's/b994465e66ce7237fc7485c2beda9af7cd4c8b4452b42aedde33dacede9a3440/168e03f1eaf58ccad2684ab0293f205bbd975083d4eadfeaed4d46747e40c223/' \
    "$work/fixed-library/PKGBUILD"
fetch_recipe fixed-module "$module_revision" icingadb-web.install icingadb-web.changelog \
    commandtransports.ini config.ini redis.ini
sed -i \
    -e 's/^pkgrel=1$/pkgrel=2/' \
    -e 's/GPL-3.0-only/GPL-3.0-or-later/' \
    -e 's/icinga-php-library>=0\.18\.0/icinga-php-library>=1.2.2/' \
    -e 's/icinga-php-thirdparty>=0\.14\.0/icinga-php-thirdparty>=1.1.0/' \
    "$work/fixed-module/PKGBUILD"
fetch_recipe framework 3e2930a36e24ca7cef7336b976670c1d6c1f294b icingaweb2.install
fetch_recipe thirdparty c0af4c1fa1b9f0e5897bf610dcd736293ed62359

for recipe in old-library fixed-library fixed-module framework thirdparty; do
    build_package "$recipe"
done

pacman -U --noconfirm "$work"/{framework,thirdparty,old-library}/*.pkg.tar.zst
module=("$work"/fixed-module/icingadb-web-1.5.2-2-any.pkg.tar.zst)
library=("$work"/fixed-library/icinga-php-library-1.2.2-1-any.pkg.tar.zst)
if pacman -U --noconfirm "${module[0]}" > "$work/rejected.log" 2>&1; then
    echo 'Pacman accepted the incompatible PHP library' >&2
    exit 1
fi
grep -F 'icinga-php-library>=1.2.2' "$work/rejected.log"
pacman -U --noconfirm "${library[0]}" "${module[0]}"
printf 'extension=intl\nextension=gettext\n' > /etc/php/conf.d/icinga-web-test.ini
icingacli module enable icingadb
icingacli module list > "$work/module-list"
cat "$work/module-list"
grep -E '^icingadb[[:space:]]+1\.5\.2[[:space:]]+enabled' "$work/module-list"
pacman -Q icinga-php-library icingadb-web

stage="$(mktemp -d /output/.icinga-web-arch-stage.XXXXXXXX)"
chmod 0755 "$stage"
mkdir "$stage/licenses"
cp "${library[0]}" "${module[0]}" "$work"/fixed-*/*.src.tar.gz "$stage/"
cp -a /usr/share/licenses/{icinga-php-library,icingadb-web} "$stage/licenses/"
cp /opt/nrpe/BUILD-RECIPE-MIT.txt "$stage/licenses/"
printf 'icinga-php-library AUR recipe: %s/%s/PKGBUILD\nicingadb-web AUR recipe: %s/%s/PKGBUILD\n' \
    "$mirror" "$library_revision" "$mirror" "$module_revision" > "$stage/source-manifest.txt"
(
    cd "$stage"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
    sha256sum --strict -c SHA256SUMS
)
mv -T -- "$stage" "$destination"
stage=''
echo 'PASS: Arch Icinga DB Web rejected the old library and loaded with the updated package'
