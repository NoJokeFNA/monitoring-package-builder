%global _lto_cflags %{nil}

Name: icinga2
Version: @VERSION@
Release: 1.nrpecustom%{?dist}
Summary: Icinga 2 monitoring core for Enterprise Linux
License: GPL-3.0-or-later WITH cryptsetup-OpenSSL-exception AND MIT AND BSL-1.0 AND BSD-3-Clause AND LGPL-2.1-or-later
URL: https://icinga.com/
Source0: icinga2-%{version}.tgz
Source1: NOTICE.md
Source2: BUILD-RECIPE-MIT.txt
Source3: LGPL-2.1.txt
ExclusiveArch: x86_64
BuildRequires: bison, boost-devel, cmake, flex, gcc-c++, libedit-devel, make
BuildRequires: ninja-build, openssl-devel, systemd-devel, systemd-rpm-macros
%if 0%{?rhel} == 8
BuildRequires: gcc-toolset-15-gcc-c++, gcc-toolset-15-annobin-plugin-gcc
%endif
Requires: logrotate
Requires(pre): shadow-utils
%{?systemd_requires}

%description
Icinga 2 monitoring core for local checks and distributed monitoring. This
build includes Icinga DB support and the systemd service.

%prep
%autosetup
grep -Fx 'Version: %{version}' ICINGA2_VERSION

%build
%if 0%{?rhel} == 8
source /opt/rh/gcc-toolset-15/enable
%endif
cmake -S . -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=%{_prefix} \
    -DCMAKE_INSTALL_LIBDIR=%{_lib} \
    -DCMAKE_INSTALL_SBINDIR=bin \
    -DCMAKE_INSTALL_SYSCONFDIR=%{_sysconfdir} \
    -DCMAKE_INSTALL_LOCALSTATEDIR=%{_localstatedir} \
    -DCMAKE_C_FLAGS_RELEASE="%{optflags} -g0 -DNDEBUG" \
    -DCMAKE_CXX_FLAGS_RELEASE="%{optflags} -g0 -DNDEBUG" \
    -DCMAKE_EXE_LINKER_FLAGS=-Wl,-z,relro,-z,now,--as-needed \
    -DBoost_NO_BOOST_CMAKE=ON \
    -DUSE_SYSTEMD=ON \
    -DICINGA2_SYSCONFIGFILE=%{_sysconfdir}/sysconfig/icinga2 \
    -DICINGA2_PLUGINDIR=%{_libdir}/nagios/plugins \
    -DICINGA2_RUNDIR=/run \
    -DICINGA2_GIT_VERSION_INFO=OFF \
    -DICINGA2_WITH_ICINGADB=ON \
    -DICINGA2_WITH_COMPAT=ON \
    -DICINGA2_WITH_PERFDATA=ON \
    -DICINGA2_WITH_LIVESTATUS=ON \
    -DICINGA2_WITH_MYSQL=OFF \
    -DICINGA2_WITH_PGSQL=OFF \
    -DICINGA2_WITH_OPENTELEMETRY=OFF \
    -DBUILD_TESTING=OFF
CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-2}" cmake --build build

%install
DESTDIR="%{buildroot}" cmake --install build
licenses="%{buildroot}%{_licensedir}/%{name}"
install -Dm0644 LICENSE.md "$licenses/LICENSE.md"
install -m0644 AUTHORS "$licenses/AUTHORS"
install -m0644 "%{SOURCE1}" "$licenses/NOTICE.md"
install -m0644 "%{SOURCE2}" "$licenses/BUILD-RECIPE-MIT.txt"
for component in nlohmann_json opentelemetry-proto utf8cpp; do
    install -Dm0644 "third-party/$component/LICENSE" "$licenses/$component/LICENSE"
done
for component in mmatch socketpair execvpe; do
    install -d "$licenses/$component"
    sed '/\*\//q' "third-party/$component/$component.c" > "$licenses/$component/NOTICE"
done
install -m0644 "%{SOURCE3}" "$licenses/execvpe/LGPL-2.1.txt"

%pre
getent group icinga >/dev/null || groupadd --system icinga
getent group icingacmd >/dev/null || groupadd --system icingacmd
getent passwd icinga >/dev/null || useradd --system --gid icinga --groups icingacmd \
    --home-dir %{_localstatedir}/lib/icinga2 --no-create-home --shell /sbin/nologin icinga

%post
%systemd_post icinga2.service

%preun
%systemd_preun icinga2.service

%postun
%systemd_postun_with_restart icinga2.service

%files
%license %{_licensedir}/%{name}
%doc %{_docdir}/%{name}
%config(noreplace) %{_sysconfdir}/icinga2
%config(noreplace) %{_sysconfdir}/logrotate.d/icinga2
%config(noreplace) %{_sysconfdir}/sysconfig/icinga2
%{_sysconfdir}/bash_completion.d/icinga2
%{_unitdir}/icinga2.service
%{_bindir}/icinga2
%{_prefix}/lib/icinga2
%{_libdir}/icinga2
%{_libdir}/nagios/plugins/check_nscp_api
%{_datadir}/icinga2
%{_mandir}/man8/icinga2.8*
%attr(0750,icinga,icinga) %{_localstatedir}/cache/icinga2
%attr(0750,icinga,icinga) %{_localstatedir}/lib/icinga2
%attr(0750,icinga,icinga) %{_localstatedir}/log/icinga2
%attr(0750,icinga,icinga) %{_localstatedir}/spool/icinga2
