Name: icinga-stack
Version: 1
Release: 2.nrpecustom%{?dist}
Summary: Install the native Icinga server stack on Enterprise Linux
License: MIT
URL: https://github.com/NoJokeFNA/monitoring-package-builder
Source0: STACK-NOTICE.md
Source1: BUILD-RECIPE-MIT.txt
BuildArch: noarch
Requires: icinga2 >= 2.16.7
Requires: icingadb = 1.6.0-1.nrpecustom%{?dist}
Requires: icingaweb2 = 2.14.1-1.nrpecustom%{?dist}
Requires: icingadb-web = 1.5.2-1.nrpecustom%{?dist}
%if 0%{?rhel} >= 10
Requires: valkey >= 8.0
%else
Requires: redis >= 6.2
%endif
%if 0%{?rhel} == 8
Requires: mariadb-server >= 3:10.11
%else
Requires: mariadb-server >= 10.2.2
%endif
Requires: nagios-plugins-dummy, nagios-plugins-ping, nagios-plugins-load
Requires: nagios-plugins-disk, nagios-plugins-http, nagios-plugins-procs
Requires: nagios-plugins-ssh, nagios-plugins-swap, nagios-plugins-users

%description
Installs Icinga 2, Icinga DB, Icinga Web and the Icinga DB Web module,
with a native Redis-compatible server, MariaDB and basic monitoring plugins. Configuration
is performed by the administrator after installation.

%prep
cp %{SOURCE0} STACK-NOTICE.md
cp %{SOURCE1} BUILD-RECIPE-MIT.txt

%files
%license STACK-NOTICE.md BUILD-RECIPE-MIT.txt
