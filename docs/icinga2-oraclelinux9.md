# Icinga 2 for Oracle Linux 9

The optional `icinga2-oraclelinux9` target builds Icinga 2.16.7 for
Oracle Linux 9 x86_64. It uses Oracle Linux containers and public inputs.
Select it explicitly. It is outside `all` and the standard NRPE release bundle.

```sh
python3 nrpe.py verify icinga2-oraclelinux9
```

Compilation uses two jobs by default. For a builder with more memory, set
`CMAKE_BUILD_PARALLEL_LEVEL` in the shell before starting the workflow.

The build produces a single core RPM with the Icinga DB output feature and
a systemd unit. MySQL/PostgreSQL IDO and OpenTelemetry are disabled. Plugins,
Icinga DB and Icinga Web are separately installed products. The package is
intended for a fresh installation. Replacing an existing vendor installation
with its split RPMs requires a separate migration and upgrade test.

## Files and licensing

Find these files in `output/icinga2-oraclelinux9/`:

- `icinga2-2.16.7-1.nrpecustom.el9.x86_64.rpm` with the core program and
  configuration.
- `icinga2-2.16.7-1.nrpecustom.el9.src.rpm` with the identical upstream
  archive, RPM recipe and notice files.
- `licenses/`, `source-manifest.txt` and `SHA256SUMS`.

The builder checks the SHA-256 and signature of the
[public Icinga source RPM](https://packages.icinga.com/fedora/44/release/src/icinga2/icinga2-2.16.7-1.fc44.src.rpm)
against the [published signing identity](https://packages.icinga.com/fedora/44/release/).
It takes the verified source archive from that RPM. The RPM recipe in this
repository builds against Oracle Linux 9 libraries. Binary dependencies come
from Oracle Linux, with CodeReady Builder enabled during compilation.

Icinga 2.16.7 is GPL-3.0-or-later with the upstream OpenSSL exception where
applicable. The archive retains its original file notices. The project MIT
license covers the independently authored build recipe. If you distribute a
binary RPM, provide the matching complete source RPM and notices with it.
See the [license inventory](../THIRD_PARTY.md) and
[upstream license](https://github.com/Icinga/icinga2/blob/v2.16.7/README.md#license).

## Installation test

The workflow first verifies the artifact checksums. It then installs the
binary with DNF in a separate Oracle Linux 9 container, checks its installed
identity and service account, verifies the systemd unit and runs
`icinga2 daemon -C` on the packaged configuration. It starts and stops the
daemon with a temporary local configuration and no API listener. To repeat
these checks against the existing output:

```sh
python3 nrpe.py test icinga2-oraclelinux9
```

This validates a fresh package transaction and a local daemon run. A real
systemd boot, SELinux enforcing operation, distributed connections, upgrade and
rollback require separate tests. The package does not include an Icinga-specific
SELinux policy. The generated RPM is unsigned. Use the project's SHA-256
manifest to verify a local copy from a trusted source.
