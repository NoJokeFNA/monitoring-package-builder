# Full Icinga stack for Oracle Linux 9 x86_64

The native stack contains the project's Icinga 2 core, Icinga DB 1.6.0,
Icinga Web 2.14.1 and Icinga DB Web 1.5.2. The `icinga-stack` metapackage
pulls these components and their PHP libraries and translations. Redis,
MariaDB, Apache, PHP 8.3 and the basic monitoring plugins come from Oracle
Linux 9 repositories. Director and other optional Icinga modules are outside
this stack.

An [Oracle Linux 10 target](icinga-stack-oraclelinux10.md) builds the same
components natively and uses Valkey for the Redis protocol.

## Build and verify

Run from the checkout on a workstation with Docker Compose. First build
and verify the [core RPM](icinga2-oraclelinux9.md). Use `--rebuild` with that
command when replacing existing core artifacts explicitly.

```sh
python3 nrpe.py verify icinga2-oraclelinux9
docker compose -f compose.icinga-stack.yaml build icinga-stack-oraclelinux9
docker compose -f compose.icinga-stack.yaml run --rm icinga-stack-oraclelinux9
docker compose -f compose.icinga-stack.yaml --profile integration build test-icinga-stack-oraclelinux9
docker compose -f compose.icinga-stack.yaml --profile integration run --rm test-icinga-stack-oraclelinux9
```

The stack build verifies the existing core package and source checksums,
then adds the stack RPMs and their matching source RPMs under
`output/icinga-stack-oraclelinux9/`. Pass `--rebuild` after the Compose build
service name to replace an existing stack output. It verifies each pinned public Icinga
source RPM with the Icinga signing key and the reviewed SHA-256 digest from
`packaging/icinga-stack-oraclelinux9/sources.sha256`. The Fedora source
archives supply upstream code. Build and runtime libraries come from OL9.
Icinga DB uses OL9's Go toolchain and the Go module hashes in upstream
`go.sum`. Its source RPM includes the vendored modules, module inventory and
recipe for a network-free compilation with the listed build tools.

The output includes per-package notices, the source provenance for the core
and stack, and a `SHA256SUMS` that covers all files. The locally built RPMs are
unsigned. Keep corresponding sources and notices with any binary distribution.
See the [license inventory](../THIRD_PARTY.md) and
[upstream installation guides](https://icinga.com/docs/get-started/latest/).

The integration container installs only `icinga-stack` by name from an
isolated repository of the verified build outputs. It checks dependency
resolution, matching SRPMs, systemd unit definitions, the authenticated Icinga API, and the host data path from
Icinga 2 through Redis and Icinga DB to MariaDB, and an authenticated
Icinga DB Web view of the same host. Services run inside the disposable
container. Test a real systemd boot, SELinux enforcing operation, upgrades
and rollback separately before production use.

## Automatic release

Each push to master runs the core and full-stack builds in GitHub Actions.
The stack job reuses the verified Icinga 2 RPM and SRPM from the same run and
installs the full stack in a fresh OL9 container before packaging the release.
Pull requests with build changes and manual workflow runs validate the stack
and produce a downloadable workflow artifact.

After a successful master build, the workflow uploads the ZIP, a SHA-256
manifest and the test report to a draft release. It downloads and verifies
the assets before publishing the separate GitHub release tagged
<code>icinga-stack-ol9-build-&lt;commit&gt;</code>. The ZIP contains the RPMs,
their matching SRPMs, license notices, source provenance and package checksums.
Verify both levels after downloading the files.

    sha256sum --strict -c SHA256SUMS
    unzip icinga-stack-ol9-x86_64.zip
    cd icinga-stack-oraclelinux9
    sha256sum --strict -c SHA256SUMS

## Install on a fresh OL9 x86_64 host

Copy the complete output directory from a trusted source. Check the files
before installing. Enable the Oracle EPEL repository for the monitoring
plugins and select the OL9 PHP 8.3 stream.

```sh
sha256sum --strict --check SHA256SUMS
sudo dnf install oracle-epel-release-el9
sudo dnf module enable php:8.3
sudo dnf --enablerepo=ol9_developer_EPEL install ./*.x86_64.rpm ./*.noarch.rpm
```

The RPM transaction installs the software and its service definitions.
The administrator creates credentials and enables the services.

1. Start MariaDB and Redis. Create separate databases and least-privilege
   accounts for Icinga DB and Icinga Web. Import
   `/usr/share/icingadb/schema/mysql/schema.sql` into the Icinga DB database.
2. Prepare the runtime directories with
   `sudo /usr/lib/icinga2/prepare-dirs /etc/sysconfig/icinga2`.
   For initial API setup with this root-owned configuration, run
   `sudo env ICINGA2_USER=root ICINGA2_GROUP=root icinga2 api setup`.
   Give the daemon ownership of the generated PKI directories and files with
   `sudo find /var/lib/icinga2/ca /var/lib/icinga2/certs -xdev \( -type d -o -type f \) -exec chown --no-dereference icinga:icinga -- {} +`.
   Set the Redis port in `/etc/icinga2/features-available/icingadb.conf`
   to `6379` for standard OL9 Redis. The Core RPM keeps configuration
   root-owned. Enable the feature as root with
   `sudo ln -s ../features-available/icingadb.conf /etc/icinga2/features-enabled/icingadb.conf`.
   Run `icinga2 daemon -C` before starting Icinga 2.
3. Set the SQL connection and the same Redis host and port in
   `/etc/icingadb/config.yml`. Start Icinga DB after Icinga 2.
4. Start PHP-FPM and Apache. Generate the web setup token with
   `sudo icingacli setup token create` and complete the setup at
   `/icingaweb2/setup`. Enter the SQL, Redis and API connections in the
   Icinga DB Web setup. See the [upstream web setup](https://icinga.com/docs/get-started/latest/doc/11-websetup/).

The recipes do not install an Icinga-specific SELinux policy. Configure
production TLS, access controls and applicable SELinux policy for your
deployment.
