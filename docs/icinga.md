# Install Icinga packages

Choose the guide for the distribution and major version on your x86_64 host.
Download the matching archive and `SHA256SUMS` from the [latest package release](https://github.com/NoJokeFNA/monitoring-package-builder/releases/latest). Each guide also explains how to build the packages locally.

| Platform | Packages | Installation guide |
| --- | --- | --- |
| Oracle Linux 8 | Full Icinga stack | [Oracle Linux 8](icinga-stack-oraclelinux8.md) |
| Oracle Linux 9 | Full Icinga stack or standalone Icinga 2 | [Full stack](icinga-stack-oraclelinux9.md) · [Standalone core and agent](icinga2-oraclelinux9.md) |
| Oracle Linux 10 | Full Icinga stack | [Oracle Linux 10](icinga-stack-oraclelinux10.md) |
| AlmaLinux 9 and 10 | Full Icinga stack | [AlmaLinux and Rocky Linux](icinga-stack-el.md) |
| Rocky Linux 9 and 10 | Full Icinga stack | [AlmaLinux and Rocky Linux](icinga-stack-el.md) |
| Arch Linux | Icinga DB Web and Icinga PHP Library updates | [Arch Linux](icinga-web-arch.md) |

Verify the downloaded archive against the release checksum list before extracting it. Then verify the included package checksums and follow the installation guide for that platform. See the [release asset list](releases.md#assets-and-naming) for archive names.
