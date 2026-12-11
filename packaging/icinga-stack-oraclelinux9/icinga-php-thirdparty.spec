Name: icinga-php-thirdparty
Version: 1.1.0
Release: 1.nrpecustom%{?dist}
Summary: PHP libraries for Icinga Web
License: MIT AND LicenseRef-Icinga-Bundled-Upstream
URL: https://icinga.com/
Source0: %{name}-%{version}.tgz
Source1: BUILD-RECIPE-MIT.txt
BuildArch: noarch
Requires: php >= 8.2, php-curl, php-iconv, php-json, php-soap, php-sockets

%description
Upstream PHP libraries and assets used by the Icinga web applications.

%prep
%autosetup
cp %{SOURCE1} BUILD-RECIPE-MIT.txt

%install
install -dm0755 %{buildroot}%{_datadir}/icinga-php/vendor
cp -a . %{buildroot}%{_datadir}/icinga-php/vendor/

%files
%license LICENSE.md BUILD-RECIPE-MIT.txt THIRD_PARTY_LICENSES.md
%doc README.md
%{_datadir}/icinga-php/vendor
