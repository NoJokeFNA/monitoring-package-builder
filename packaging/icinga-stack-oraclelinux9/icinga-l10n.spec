Name: icinga-l10n
Version: 1.4.0
Release: 1.nrpecustom%{?dist}
Summary: Translations for Icinga products
License: GPL-2.0-only
URL: https://icinga.com/
Source0: %{name}-%{version}.tgz
Source1: BUILD-RECIPE-MIT.txt
BuildArch: noarch

%description
Localized messages used by Icinga Web.

%prep
%autosetup
cp %{SOURCE1} BUILD-RECIPE-MIT.txt

%install
install -dm0755 %{buildroot}%{_datadir}/icinga-L10n
cp -a . %{buildroot}%{_datadir}/icinga-L10n/

%files
%license LICENSE BUILD-RECIPE-MIT.txt
%doc README.md
%{_datadir}/icinga-L10n
