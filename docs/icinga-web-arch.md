# Icinga DB Web dependency fix for Arch Linux

The AUR recipes for Icinga DB Web 1.5.2 and Icinga PHP Library 1.2.1
allow an incompatible combination. This optional target rebuilds the
library at 1.2.2 and tightens the DB Web dependency metadata to match the
requirements shipped in its module. It retains the AUR package names,
install paths and backup settings. Existing Icinga Core, DB and Web
installations can retain their packages.

```sh
export NRPE_CA_PEM=''
docker compose -f compose.icinga-arch.yaml run --build --rm icinga-web-arch
```

The native build in a disposable Arch Linux container verifies that
Pacman rejects DB Web with the older library. It installs both corrected
packages and enables the module using `icingacli`.

The output directory `output/icinga-web-arch/` contains the two binary
packages, their complete `makepkg` source archives, upstream licenses, the
AUR recipe provenance and `SHA256SUMS`. After verifying the manifest,
install both packages together on a compatible Arch system with Icinga
Web and the PHP third-party library already installed. Enable the Intl
and Gettext extensions in the PHP interpreter used by Icinga Web.

```sh
sha256sum --strict -c SHA256SUMS
sudo pacman -U icinga-php-library-*.pkg.tar.zst icingadb-web-*.pkg.tar.zst
```
