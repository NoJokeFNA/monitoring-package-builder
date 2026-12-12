# Full Icinga stack for Oracle Linux 8 x86_64

The optional build packages Icinga 2, Icinga DB, Icinga Web and Icinga DB
Web with a metapackage and the PHP support packages. It uses Oracle Linux
8 build and runtime repositories. Enable the PHP 8.2, Redis 6 and
MariaDB 10.11 streams on the target system.

Icinga DB requires Go 1.27 or newer. The OL8 build uses Oracle's Go
compiler to bootstrap a private Go toolchain from the verified upstream
Go 1.27.5 source archive. The toolchain RPM, SRPM, licenses and provenance
are included in the output under `toolchain/` for rebuilding the Icinga
DB SRPM. Install that RPM in a build environment when rebuilding the SRPM.

## Build and test

```sh
export NRPE_CA_PEM=''
docker compose -f compose.icinga-stack.yaml --profile integration build --pull \
  icinga2-oraclelinux8 icinga-stack-oraclelinux8 test-icinga-stack-oraclelinux8
docker compose -f compose.icinga-stack.yaml run --rm icinga2-oraclelinux8
docker compose -f compose.icinga-stack.yaml run --rm icinga-stack-oraclelinux8
docker compose -f compose.icinga-stack.yaml --profile integration run --rm test-icinga-stack-oraclelinux8
```

The stack output in `output/icinga-stack-oraclelinux8/` contains nine
runtime RPMs, nine matching SRPMs, notices, build provenance, the separate
build toolchain and a SHA-256 manifest covering the full directory. Add
`--rebuild` after the stack build service name to replace an existing output.

## Install

```sh
sha256sum --strict -c SHA256SUMS
sudo dnf install oracle-epel-release-el8
sudo dnf module enable php:8.2 redis:6 mariadb:10.11
sudo dnf --enablerepo=ol8_developer_EPEL install ./*.x86_64.rpm ./*.noarch.rpm
```

Install the files in the root of the output directory on monitoring hosts.
Follow the [stack configuration](icinga-stack-oraclelinux9.md#install-on-a-fresh-ol9-x86_64-host)
after the RPM transaction, keeping OL8's Redis endpoint and PHP stream.
The integration test uses a disposable container to verify `icinga-stack` installation
and data flow through Redis and MariaDB to the authenticated Icinga DB Web view.
