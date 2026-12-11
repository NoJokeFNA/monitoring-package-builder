Name: icingaweb2
Version: 2.14.1
Release: 1.nrpecustom%{?dist}
Summary: Web interface and CLI for Icinga
License: GPL-3.0-or-later
URL: https://icinga.com/icinga-web
Source0: %{name}-%{version}.tgz
Source1: icingaweb2.conf
Source2: icingacli
Source3: BUILD-RECIPE-MIT.txt
BuildArch: noarch
Requires: httpd
Requires: php >= 8.2
Requires: php-cli, php-fpm, php-curl, php-dom, php-fileinfo, php-gd
Requires: php-gettext, php-intl, php-json, php-ldap, php-mbstring, php-openssl
Requires: php-pdo, php-mysqlnd, php-pgsql, php-process, php-xml
Requires: icinga-php-library >= 1.2.2
Requires: icinga-php-thirdparty >= 1.1.0
Requires: icinga-php-legacy >= 1.1.0
Requires: icinga-l10n >= 1.4.0
Requires(pre): shadow-utils
Requires(post): shadow-utils, httpd

%description
Icinga Web provides the PHP framework, web setup and command line interface.

%prep
%autosetup
cp %{SOURCE3} BUILD-RECIPE-MIT.txt

%install
install -dm0755 %{buildroot}%{_datadir}/icingaweb2
cp -a application bin library modules public schema %{buildroot}%{_datadir}/icingaweb2/
install -dm2770 %{buildroot}%{_sysconfdir}/icingaweb2/{enabledModules,modules}
install -dm2770 %{buildroot}%{_localstatedir}/{cache,lib,log}/icingaweb2
install -Dpm0644 %{SOURCE1} %{buildroot}%{_sysconfdir}/httpd/conf.d/icingaweb2.conf
install -Dpm0755 %{SOURCE2} %{buildroot}%{_bindir}/icingacli

%pre
getent group icingaweb2 >/dev/null || groupadd --system icingaweb2

%post
usermod -a -G icingaweb2 apache

%files
%license LICENSE.md BUILD-RECIPE-MIT.txt
%doc README.md CHANGELOG.md
%{_bindir}/icingacli
%{_datadir}/icingaweb2
%config(noreplace) %{_sysconfdir}/httpd/conf.d/icingaweb2.conf
%attr(2770,root,icingaweb2) %dir %{_sysconfdir}/icingaweb2
%attr(2770,root,icingaweb2) %dir %{_sysconfdir}/icingaweb2/enabledModules
%attr(2770,root,icingaweb2) %dir %{_sysconfdir}/icingaweb2/modules
%attr(2770,root,icingaweb2) %dir %{_localstatedir}/cache/icingaweb2
%attr(2770,root,icingaweb2) %dir %{_localstatedir}/lib/icingaweb2
%attr(2770,root,icingaweb2) %dir %{_localstatedir}/log/icingaweb2
