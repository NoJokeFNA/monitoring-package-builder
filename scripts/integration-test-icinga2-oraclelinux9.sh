#!/usr/bin/env bash
set -Eeuo pipefail
. /etc/os-release
[[ "$ID" == ol && "${VERSION_ID%%.*}" == 9 && "$(uname -m)" == x86_64 ]]

cd /packages
sha256sum --strict -c SHA256SUMS
shopt -s nullglob
binaries=(icinga2-*.x86_64.rpm)
sources=(icinga2-*.src.rpm)
(( ${#binaries[@]} == 1 && ${#sources[@]} == 1 ))
[[ "$(rpm -qp --qf '%{SOURCERPM}' "${binaries[0]}")" == "${sources[0]}" ]]
version="$(rpm -qp --qf '%{VERSION}' "${binaries[0]}")"
for item in icinga2.spec "icinga2-$version.tgz" NOTICE.md BUILD-RECIPE-MIT.txt LGPL-2.1.txt; do
    rpm -qpl "${sources[0]}" | grep -Fx "$item"
done

dnf -y --refresh install "/packages/${binaries[0]}"
[[ "$(rpm -q --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' icinga2)" == "${binaries[0]}" ]]
icinga2 --version
id icinga
test -r /usr/share/licenses/icinga2/LICENSE.md
systemd-analyze verify /usr/lib/systemd/system/icinga2.service
/usr/lib/icinga2/prepare-dirs /etc/sysconfig/icinga2
icinga2 daemon -C

work="$(mktemp -d)"
pid=''
cleanup() {
    if [[ -n "$pid" ]]; then
        kill "$pid" 2>/dev/null || true
        wait "$pid" || true
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT
chmod 755 "$work"
# Use a standalone configuration with no API listener or external checks.
cat > "$work/icinga2.conf" <<'CONFIG'
object FileLogger "installation-test" {
  path = "/var/log/icinga2/installation-test.log"
  severity = "information"
}
CONFIG
icinga2 daemon -c "$work/icinga2.conf" > "$work/daemon.log" 2>&1 &
pid=$!
for (( attempt = 0; attempt < 30; attempt++ )); do
    if ! kill -0 "$pid" 2>/dev/null; then
        cat "$work/daemon.log"
        exit 1
    fi
    if grep -Fq 'Activated all objects.' /var/log/icinga2/installation-test.log 2>/dev/null; then
        kill "$pid"
        wait "$pid"
        pid=''
        echo 'PASS: fresh Oracle Linux 9 installation, configuration, systemd unit and daemon startup'
        exit 0
    fi
    sleep 1
done
cat "$work/daemon.log"
exit 1
