# Full Icinga stack for Oracle Linux 10 x86_64

The optional native target builds Icinga 2, Icinga DB, Icinga Web, Icinga DB
Web and their PHP support packages. The `icinga-stack` metapackage brings in
Valkey, MariaDB and the monitoring plugins. The shared recipes use signed
public Icinga source RPMs. Oracle Linux 10 supplies the build tools and
runtime libraries.

## Build and test

Run these commands from the repository with Linux containers. Leave
`NRPE_CA_PEM` empty unless your environment requires a custom CA.

```sh
export NRPE_CA_PEM=''
docker compose -f compose.icinga-stack.yaml --profile integration build --pull \
  icinga2-oraclelinux10 icinga-stack-oraclelinux10 test-icinga-stack-oraclelinux10
docker compose -f compose.icinga-stack.yaml run --rm icinga2-oraclelinux10
docker compose -f compose.icinga-stack.yaml run --rm icinga-stack-oraclelinux10
docker compose -f compose.icinga-stack.yaml --profile integration run --rm test-icinga-stack-oraclelinux10
```

The final output in `output/icinga-stack-oraclelinux10/` contains nine RPMs,
their matching SRPMs, per-package licenses, source provenance and
`SHA256SUMS`. To replace a previously exported stack, add `--rebuild` after
the stack build service name. The integration test installs the packages from
a local repository, validates the unit definitions and verifies the
authenticated Icinga API and the flow of a host check through Valkey and
MariaDB to Icinga DB Web.

## Install on a fresh OL10 host

Copy the package directory to the host and verify its checksums before
installing the RPMs. Oracle AppStream provides PHP, MariaDB and Valkey.
Oracle EPEL supplies the Nagios plugins.

```sh
sha256sum --strict -c SHA256SUMS
sudo dnf install oracle-epel-release-el10
sudo dnf install ./*.x86_64.rpm ./*.noarch.rpm
```

Follow the [stack configuration steps](icinga-stack-oraclelinux9.md#install-on-a-fresh-ol9-x86_64-host)
after the package transaction. On OL10, start `valkey.service` in the
database setup step and use its address and port in the Icinga 2, Icinga DB
and Icinga DB Web configurations. The Icinga configuration still labels
these settings Redis. The integration test uses a local Valkey endpoint on
port 6379.

The RPMs are unsigned. The container test starts the services directly.
Validate systemd boot, the target SELinux policy and database upgrades for
your deployment.
