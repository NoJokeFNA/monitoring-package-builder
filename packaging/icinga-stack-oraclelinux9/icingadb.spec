Name: icingadb
Version: 1.6.0
Release: 1.nrpecustom%{?dist}
Summary: Synchronize Icinga monitoring data into a SQL database
License: GPL-2.0-only AND LicenseRef-IcingaDB-Vendored
URL: https://icinga.com/icinga-db
Source0: %{name}-%{version}.tgz
Source1: %{name}-%{version}-vendor.tar.gz
Source2: icingadb.service
Source3: BUILD-RECIPE-MIT.txt
%if 0%{?rhel} == 8
BuildRequires: icinga-go-toolset >= 1.27
%else
BuildRequires: golang >= 1.27
%endif
BuildRequires: gcc
BuildRequires: systemd-rpm-macros
Requires(pre): shadow-utils
ExclusiveArch: x86_64
%global debug_package %{nil}
%{?systemd_requires}

%description
Icinga DB reads monitoring data from Redis and synchronizes it to SQL.
The source RPM contains the vendored Go modules for offline compilation.

%prep
%autosetup
tar -xzf %{SOURCE1}
test -s vendor/modules.txt

%build
export GOTOOLCHAIN=local
export GOPROXY=off
%if 0%{?rhel} == 8
icinga-go build -mod=vendor -buildvcs=false -trimpath -o . ./cmd/...
%else
go build -mod=vendor -buildvcs=false -trimpath -o . ./cmd/...
%endif

%install
install -Dpm 0755 icingadb %{buildroot}%{_bindir}/icingadb
install -Dpm 0755 icingadb-migrate %{buildroot}%{_bindir}/icingadb-migrate
install -dm 0750 %{buildroot}%{_sysconfdir}/icingadb
install -pm 0640 config.example.yml %{buildroot}%{_sysconfdir}/icingadb/config.yml
install -Dpm 0644 %{SOURCE2} %{buildroot}%{_unitdir}/icingadb.service
install -dm 0755 %{buildroot}%{_datadir}/icingadb
cp -a schema %{buildroot}%{_datadir}/icingadb/
licenses=%{buildroot}%{_licensedir}/%{name}
install -Dm0644 LICENSE "$licenses/LICENSE"
install -m0644 %{SOURCE3} "$licenses/BUILD-RECIPE-MIT.txt"
find vendor -type f \( -iname 'license*' -o -iname 'copying*' -o -iname 'notice*' -o -iname 'patents*' \) \
    -exec cp --parents -t "$licenses" {} +
install -m0644 vendor/modules.txt "$licenses/GO-MODULES.txt"

%pre
getent passwd icingadb >/dev/null || useradd -rU -d /etc/icingadb -s /sbin/nologin icingadb

%post
%systemd_post icingadb.service

%preun
%systemd_preun icingadb.service

%postun
%systemd_postun_with_restart icingadb.service

%files
%doc README.md
%license %{_licensedir}/%{name}
%{_bindir}/icingadb
%{_bindir}/icingadb-migrate
%{_unitdir}/icingadb.service
%{_datadir}/icingadb
%attr(0750,icingadb,root) %dir %{_sysconfdir}/icingadb
%attr(0640,icingadb,root) %config(noreplace) %{_sysconfdir}/icingadb/config.yml
