Name: icinga-php-library
Version: 1.2.2
Release: 1.nrpecustom%{?dist}
Summary: PHP libraries for Icinga Web
License: MIT
URL: https://icinga.com/
Source0: %{name}-%{version}.tgz
Source1: BUILD-RECIPE-MIT.txt
BuildArch: noarch
Requires: php >= 8.2, php-gettext, php-intl, php-json, php-openssl, php-pdo

%description
Upstream PHP libraries and assets used by the Icinga web applications.

%prep
%autosetup
cp %{SOURCE1} BUILD-RECIPE-MIT.txt

%install
install -dm0755 %{buildroot}%{_datadir}/icinga-php/ipl
cp -a . %{buildroot}%{_datadir}/icinga-php/ipl/

%files
%license LICENSE BUILD-RECIPE-MIT.txt
%doc README.md
%{_datadir}/icinga-php/ipl
