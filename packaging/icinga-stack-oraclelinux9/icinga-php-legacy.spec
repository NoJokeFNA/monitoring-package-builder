Name: icinga-php-legacy
Version: 1.1.0
Release: 1.nrpecustom%{?dist}
Summary: PHP libraries for Icinga Web
License: MIT
URL: https://icinga.com/
Source0: %{name}-%{version}.tgz
Source1: BUILD-RECIPE-MIT.txt
BuildArch: noarch
Requires: php >= 8.2

%description
Upstream PHP libraries and assets used by the Icinga web applications.

%prep
%autosetup
cp %{SOURCE1} BUILD-RECIPE-MIT.txt

%install
install -dm0755 %{buildroot}%{_datadir}/icinga-php/legacy
cp -a . %{buildroot}%{_datadir}/icinga-php/legacy/

%files
%license LICENSE BUILD-RECIPE-MIT.txt
%doc README.md
%{_datadir}/icinga-php/legacy
