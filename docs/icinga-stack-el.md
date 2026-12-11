# Full Icinga stack for AlmaLinux and Rocky Linux

The optional native target builds Icinga 2, Icinga DB, Icinga Web and
Icinga DB Web with their PHP support packages on x86_64. EL9 uses Redis
and EL10 uses Valkey. The services use MariaDB, Apache and PHP from the
target system. The recipes use signed public Icinga source RPMs.

## Build and test

Select a distribution and major version. Use the same values for the
core build, stack build and integration test.

| Target | EL_DISTRO | EL_IMAGE | EL_MAJOR |
| --- | --- | --- | --- |
| AlmaLinux 9 | almalinux | almalinux | 9 |
| AlmaLinux 10 | almalinux | almalinux | 10 |
| Rocky Linux 9 | rocky | rockylinux/rockylinux | 9 |
| Rocky Linux 10 | rocky | rockylinux/rockylinux | 10 |

```sh
export EL_DISTRO=rocky EL_IMAGE=rockylinux/rockylinux EL_MAJOR=10 NRPE_CA_PEM=''
docker compose -f compose.icinga-stack-el.yaml --profile integration build --pull \
  icinga2 icinga-stack test-icinga-stack
docker compose -f compose.icinga-stack-el.yaml run --rm icinga2
docker compose -f compose.icinga-stack-el.yaml run --rm icinga-stack
docker compose -f compose.icinga-stack-el.yaml --profile integration run --rm test-icinga-stack
```

The stack output is under `output/icinga-stack-` followed by the
distribution and major version, such as `output/icinga-stack-rocky10/`.
It contains nine RPMs, nine matching SRPMs, their notices, source provenance
and a SHA-256 manifest. Add `--rebuild` after the `icinga-stack` service
name to replace its existing output. The test installs the metapackage from
an isolated local repository and verifies the API, monitoring data flow,
and authenticated host view in Icinga DB Web.

## Install

Verify the checksums in the package directory. Install the EPEL release
package for the Nagios plugins. Enable PHP 8.3 on EL9.

```sh
sha256sum --strict -c SHA256SUMS
sudo dnf install epel-release
# EL9
sudo dnf module enable php:8.3
# EL9 and EL10
sudo dnf --enablerepo=crb,epel install ./*.x86_64.rpm ./*.noarch.rpm
```

Configure the services using the [EL9 setup](icinga-stack-oraclelinux9.md#install-on-a-fresh-ol9-x86_64-host)
or [EL10 setup](icinga-stack-oraclelinux10.md#install-on-a-fresh-ol10-host) for
the corresponding major version after the package transaction.
