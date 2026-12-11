# Icinga 2 for Oracle Linux 9

The optional `icinga2-oraclelinux9` target builds the latest stable Icinga 2
release for Oracle Linux 9 x86_64. Select it explicitly. It is outside `all`
and the standard NRPE release bundle.

For Icinga DB, Icinga Web and the Icinga DB Web module, see the
[full Oracle Linux 9 stack](icinga-stack-oraclelinux9.md).

## Install a published package

Download the binary RPM, corresponding source RPM, notices archive,
`verification.json` and `SHA256SUMS` from the
[project's Icinga releases](https://github.com/NoJokeFNA/monitoring-package-builder/releases?q=Icinga+2)
into a directory containing only that release's files. On Oracle Linux 9
x86_64, verify the downloads and install the binary:

```sh
sha256sum --strict --check SHA256SUMS &&
    sudo dnf install ./icinga2-*.el9.x86_64.rpm
sudo icinga2 daemon -C
sudo systemctl enable --now icinga2
```

The build produces a core RPM with the Icinga DB output feature and a systemd
unit. MySQL/PostgreSQL IDO and OpenTelemetry are disabled. Plugins, Icinga DB
and Icinga Web are separately installed products. Replacing an existing vendor
installation with its split RPMs requires a separate migration and upgrade test.

## Build the latest stable release

```sh
python3 nrpe.py verify icinga2-oraclelinux9
```

Compilation uses two jobs by default. For a builder with more memory, set
`CMAKE_BUILD_PARALLEL_LEVEL` in the shell before starting the workflow. Use
`--rebuild` to replace an existing package output explicitly.

The builder reads the current [stable upstream release](https://github.com/Icinga/icinga2/releases/latest)
and looks for its matching source RPM in the [public Icinga source feed](https://packages.icinga.com/fedora/44/release/src/icinga2/).
The Fedora feed supplies the source archive. Compilation and runtime
dependencies come from Oracle Linux 9. The build requires a signature from
the pinned Icinga key and checks the package identity before extracting code.
If the matching signed source RPM is unavailable, the build fails and can be
retried once the feed publishes it.

## Automatic release

Each merge into `master` triggers the
[Icinga release workflow](../.github/workflows/icinga2-oraclelinux9.yml).
It builds the latest stable source and runs the installation test on a fresh
Oracle Linux 9 x86_64 container. It prepares the RPM, matching SRPM, notices
archive, verification report and SHA-256 manifest from that exact Git commit.
Only the master push job can publish. It uploads a GitHub release draft,
downloads the uploaded assets, and checks their digests before publishing the
separate release. The NRPE release remains the repository's latest release.

The release compares packaged license notices with the
[reviewed license inventory](../packaging/icinga2-oraclelinux9/release-license-review.json).
A change to the notices requires review before publication. Update the inventory
after reviewing the changes in the corresponding upstream source. If an upload
leaves an incomplete draft, inspect it before rerunning the workflow.

## Files and licensing

The files in `output/icinga2-oraclelinux9/` include the binary RPM, its matching
SRPM, `licenses/`, `source-manifest.txt` and `SHA256SUMS`. The two RPM names
record the actual version. The source manifest records the upstream release,
source RPM, source and archive SHA-256 digests, and signing key. The generated
SRPM contains the identical upstream archive, RPM recipe and notice files.

Icinga 2 is GPL-3.0-or-later with the upstream OpenSSL exception where
applicable. The archive retains its original file notices. The project MIT
license covers the independently authored build recipe. Distribute the matching
complete source RPM and notices with any binary release. See the
[license inventory](../THIRD_PARTY.md). The generated binary RPM is unsigned.

## Installation test

The workflow first verifies the artifact checksums. It installs the binary
with DNF in a separate Oracle Linux 9 container, checks its installed identity
and service account, verifies the systemd unit and runs `icinga2 daemon -C`
on the packaged configuration. It starts and stops the daemon with a
temporary local configuration and no API listener. To repeat these checks
against the existing output:

```sh
python3 nrpe.py test icinga2-oraclelinux9
```

Real systemd boot, SELinux enforcing operation, distributed connections,
upgrade and rollback require separate tests. The package does not include an
Icinga-specific SELinux policy.
