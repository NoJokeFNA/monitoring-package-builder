Name: icingadb-web
Version: 1.5.2
Release: 1.nrpecustom%{?dist}
Summary: Icinga DB monitoring module for Icinga Web
License: GPL-3.0-or-later
URL: https://icinga.com/icinga-db
Source0: %{name}-%{version}.tgz
Source1: BUILD-RECIPE-MIT.txt
BuildArch: noarch
Requires: icingaweb2 >= 2.14.1
Requires: icinga-php-library >= 1.2.2
Requires: icinga-php-thirdparty >= 1.1.0
Requires(post): icingaweb2, coreutils
Requires(preun): coreutils

%description
Icinga DB Web displays monitoring state and history from Icinga DB.

%prep
%autosetup
cp %{SOURCE1} BUILD-RECIPE-MIT.txt

%install
install -dm0755 %{buildroot}%{_datadir}/icingaweb2/modules/icingadb
cp -a . %{buildroot}%{_datadir}/icingaweb2/modules/icingadb/

%post
if [ "$1" -eq 1 ] && [ ! -e %{_sysconfdir}/icingaweb2/enabledModules/icingadb ] && [ ! -L %{_sysconfdir}/icingaweb2/enabledModules/icingadb ]; then
    ln -s %{_datadir}/icingaweb2/modules/icingadb %{_sysconfdir}/icingaweb2/enabledModules/icingadb
fi

%preun
if [ "$1" -eq 0 ] && [ "$(readlink %{_sysconfdir}/icingaweb2/enabledModules/icingadb)" = %{_datadir}/icingaweb2/modules/icingadb ]; then
    rm -f %{_sysconfdir}/icingaweb2/enabledModules/icingadb
fi
:

%files
%license LICENSE.md BUILD-RECIPE-MIT.txt
%doc README.md
%{_datadir}/icingaweb2/modules/icingadb
