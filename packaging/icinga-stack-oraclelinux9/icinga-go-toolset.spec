Name: icinga-go-toolset
Version: 1.27.5
Release: 1.nrpecustom%{?dist}
Summary: Go toolchain for the Oracle Linux 8 Icinga DB build
License: BSD-3-Clause AND Apache-2.0
URL: https://go.dev/
Source0: https://go.dev/dl/go%{version}.src.tar.gz
Source1: BUILD-RECIPE-MIT.txt
BuildRequires: findutils, gcc, golang >= 1.26, tar, gzip
ExclusiveArch: x86_64
%global debug_package %{nil}

%description
A private Go toolchain bootstrapped with Oracle Linux's Go compiler for
building Icinga DB. The Icinga DB runtime does not require this package.

%prep
%autosetup -n go

%build
export GOROOT_BOOTSTRAP="$(go env GOROOT)"
export GOTOOLCHAIN=local
export GOMAXPROCS=6
cd src
bash make.bash

%install
goroot=%{buildroot}%{_libexecdir}/%{name}
install -d "$goroot/pkg" %{buildroot}%{_bindir}
cp -a bin lib src VERSION go.env "$goroot/"
cp -a pkg/include pkg/tool "$goroot/pkg/"
# The Linux runtime does not need the Plan 9 launchers from the source archive.
rm -- "$goroot"/src/{all,clean,make,run}.rc
cat > %{buildroot}%{_bindir}/icinga-go <<'SCRIPT'
#!/bin/sh
exec %{_libexecdir}/icinga-go-toolset/bin/go "$@"
SCRIPT
chmod 0755 %{buildroot}%{_bindir}/icinga-go
licenses=%{buildroot}%{_licensedir}/%{name}
install -Dm0644 LICENSE "$licenses/LICENSE"
install -pm0644 PATENTS %{SOURCE1} "$licenses/"
find src -path '*/vendor/*' -type f \
    \( -name LICENSE -o -name NOTICE -o -name COPYING -o -name PATENTS \) \
    -exec cp --parents -t "$licenses" {} +

%files
%license %{_licensedir}/%{name}
%{_bindir}/icinga-go
%{_libexecdir}/%{name}
