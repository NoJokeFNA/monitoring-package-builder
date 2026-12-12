#!/usr/bin/env bash
set -Eeuo pipefail
. /opt/nrpe/scripts/icinga-el-platform.sh
if [[ "$el_major" == 10 ]]; then
    datastore=valkey
else
    datastore=redis
fi
if [[ "$el_platform" != oraclelinux ]]; then
    epel_options=(--enablerepo=crb,epel)
elif [[ "$el_major" != 10 ]]; then
    epel_options=(--enablerepo="ol${el_major}_developer_EPEL")
else
    epel_options=()  # The OL10 release package enables the matching EPEL repository.
fi
shopt -s nullglob
work="$(mktemp -d)"
chmod 0755 "$work"
pids=()
cleanup() {
    local rc=$?
    if (( rc != 0 )); then
        for log in "$work"/*.log /var/log/httpd/error_log /var/log/php-fpm/error.log; do
            [[ -f "$log" ]] || continue
            printf '\n--- %s ---\n' "${log##*/}"
            tail -35 "$log"
        done
    fi
    if (( ${#pids[@]} > 0 )); then
        kill "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" 2>/dev/null || true
    fi
    rm -rf -- "$work"
    return "$rc"
}
trap cleanup EXIT

cd /packages
sha256sum --strict -c SHA256SUMS
binaries=(*.x86_64.rpm *.noarch.rpm)
sources=(*.src.rpm)
required=(icinga2 icingadb icingaweb2 icingadb-web icinga-php-library icinga-php-thirdparty icinga-php-legacy icinga-l10n icinga-stack)
(( ${#binaries[@]} == ${#required[@]} && ${#sources[@]} == ${#required[@]} ))
for rpm in "${binaries[@]}"; do
    [[ "$rpm" == *.el"$el_major".*.rpm ]]
    source="$(rpm -qp --qf '%{SOURCERPM}' "$rpm")"
    name="$(rpm -qp --qf '%{NAME}' "$rpm")"
    [[ -f "$source" && "$(rpm -qp --qf '%{NAME} %{SOURCEPACKAGE}' "$source")" == "$name 1" ]]
    [[ -d "licenses/$name" ]]
done

mkdir "$work/repo"
cp -- "${binaries[@]}" "$work/repo/"
createrepo_c "$work/repo"
dnf -y "${epel_options[@]}" --repofrompath="icinga-stack-local,file://$work/repo" \
    --setopt=icinga-stack-local.gpgcheck=0 --setopt=install_weak_deps=False install icinga-stack
rpm -q "${required[@]}"
rpm -q "$datastore"
for plugin in disk dummy http load ping procs ssh swap users; do
    test -x "/usr/lib64/nagios/plugins/check_$plugin"
done
for rpm in "${binaries[@]}"; do
    name="$(rpm -qp --qf '%{NAME}' "$rpm")"
    [[ "$(rpm -q --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' "$name")" == "$rpm" ]]
done
icinga2 --version
icingadb --version
icingacli --version
icingacli module list | grep -Ei 'icingadb.*enabled|enabled.*icingadb'
min_php=80300
if [[ "$el_major" == 8 ]]; then min_php=80200; fi
php -r 'exit(PHP_VERSION_ID < (int) $argv[1] || !extension_loaded("pdo_mysql") || !extension_loaded("intl"));' "$min_php"
systemd-analyze verify --man=no /usr/lib/systemd/system/{icinga2,icingadb,httpd,php-fpm,"$datastore",mariadb}.service

wait_for() {
    local label=$1
    shift
    for ((attempt=0; attempt<60; attempt++)); do
        if "$@" >/dev/null 2>&1; then
            return
        fi
        sleep 1
    done
    printf 'ERROR: Timed out waiting for %s\n' "$label" >&2
    return 1
}
start() {
    local name=$1
    shift
    "$@" > "$work/$name.log" 2>&1 &
    pids+=("$!")
}

install -d -o mysql -g mysql "$work/mysql"
mariadb-install-db --user=mysql --datadir="$work/mysql" --auth-root-authentication-method=socket --skip-test-db \
    > "$work/mariadb-init.log" 2>&1
socket="$work/mysql/server.sock"
start mariadb mariadbd --user=mysql --datadir="$work/mysql" --bind-address=127.0.0.1 --port=3306 \
    --socket="$socket" --pid-file="$work/mysql/server.pid"
wait_for MariaDB mariadb-admin --socket="$socket" ping
start "$datastore" "$datastore-server" --bind 127.0.0.1 --port 6379 --save '' --appendonly no --dir "$work"
wait_for "$datastore" "$datastore-cli" ping
sql() {
    mariadb --socket="$socket" -N "$@"
}
db_password="$(openssl rand -hex 18)"
web_db_password="$(openssl rand -hex 18)"
web_password="$(openssl rand -hex 18)"
password_hash="$(php -r 'echo password_hash($argv[1], PASSWORD_DEFAULT);' "$web_password")"
sql <<SQL
CREATE DATABASE icingadb CHARACTER SET utf8mb4;
CREATE DATABASE icingaweb2 CHARACTER SET utf8mb4;
CREATE USER 'icingadb'@'127.0.0.1' IDENTIFIED BY '$db_password';
CREATE USER 'icingaweb2'@'127.0.0.1' IDENTIFIED BY '$web_db_password';
GRANT ALL ON icingadb.* TO 'icingadb'@'127.0.0.1';
GRANT ALL ON icingaweb2.* TO 'icingaweb2'@'127.0.0.1';
SQL
sql icingadb < /usr/share/icingadb/schema/mysql/schema.sql
sql icingaweb2 < /usr/share/icingaweb2/schema/mysql.schema.sql
sql icingaweb2 <<SQL
INSERT INTO icingaweb_user (name, active, password_hash) VALUES ('stack-test', 1, '$password_hash');
SQL
cat > /etc/icingadb/config.yml <<YAML
database:
  type: mysql
  host: 127.0.0.1
  database: icingadb
  user: icingadb
  password: $db_password
redis:
  host: 127.0.0.1
  port: 6379
YAML

# The core RPM keeps /etc/icinga2 root-owned. Only the one-time setup runs as root.
/usr/lib/icinga2/prepare-dirs /etc/sysconfig/icinga2
ICINGA2_USER=root ICINGA2_GROUP=root icinga2 api setup --cn localhost
find /var/lib/icinga2/{ca,certs} -xdev \( -type d -o -type f \) \
    -exec chown --no-dereference icinga:icinga -- {} +
sed -i '/^object ApiListener "api" {/a\    bind_host = "127.0.0.1"' /etc/icinga2/features-available/api.conf
api_password="$(openssl rand -hex 18)"
cat > /etc/icinga2/conf.d/api-users.conf <<ICINGA
object ApiUser "stack-api" {
    password = "$api_password"
    permissions = [ "objects/query/Host", "status/query" ]
}
ICINGA
ln -s ../features-available/icingadb.conf /etc/icinga2/features-enabled/icingadb.conf
cat > /etc/icinga2/features-available/icingadb.conf <<'ICINGA'
object IcingaDB "icingadb" {
    host = "127.0.0.1"
    port = 6379
}
ICINGA
cat > /etc/icinga2/conf.d/stack-smoke.conf <<'ICINGA'
object Host "stack-smoke-host" {
    address = "127.0.0.1"
    check_command = "icinga"
    check_interval = 5s
    retry_interval = 5s
}
ICINGA
icinga2 daemon -C
start icinga2 icinga2 daemon
api_host() {
    curl -fsS --cacert /var/lib/icinga2/certs/ca.crt --user "stack-api:$api_password" \
        'https://localhost:5665/v1/objects/hosts/stack-smoke-host'
}
wait_for 'authenticated Icinga 2 API' api_host
api_host | grep -F 'stack-smoke-host' > /dev/null
start icingadb runuser -u icingadb -- /usr/bin/icingadb --config /etc/icingadb/config.yml
host_synced() {
    [[ "$(sql icingadb -e "SELECT COUNT(*) FROM host_state JOIN host ON host.id = host_state.host_id WHERE host.name='stack-smoke-host'")" == 1 ]]
}
wait_for "Icinga Core to $datastore to MariaDB data flow" host_synced
printf 'PASS: Icinga 2 monitoring data reached MariaDB through %s and Icinga DB\n' "$datastore"

install -d -m2770 -g icingaweb2 /etc/icingaweb2/modules/icingadb
cat > /etc/icingaweb2/config.ini <<'INI'
[global]
config_resource = icingaweb2
INI
cat > /etc/icingaweb2/resources.ini <<INI
[icingaweb2]
type = db
db = mysql
host = 127.0.0.1
dbname = icingaweb2
username = icingaweb2
password = "$web_db_password"
charset = utf8mb4

[icingadb]
type = db
db = mysql
host = 127.0.0.1
dbname = icingadb
username = icingadb
password = "$db_password"
charset = utf8mb4
INI
cat > /etc/icingaweb2/authentication.ini <<'INI'
[stack-web]
backend = db
resource = icingaweb2
INI
cat > /etc/icingaweb2/roles.ini <<'INI'
[stack-admin]
users = "stack-test"
permissions = "*"
INI
cat > /etc/icingaweb2/modules/icingadb/config.ini <<'INI'
[icingadb]
resource = icingadb
INI
cat > /etc/icingaweb2/modules/icingadb/redis.ini <<'INI'
[redis1]
host = 127.0.0.1
port = 6379
INI
cat > /etc/icingaweb2/modules/icingadb/commandtransports.ini <<INI
[local]
transport = api
host = localhost
port = 5665
username = stack-api
password = "$api_password"
INI
chgrp icingaweb2 /etc/icingaweb2/{config,resources,authentication,roles}.ini /etc/icingaweb2/modules/icingadb/*.ini
chmod 0640 /etc/icingaweb2/{config,resources,authentication,roles}.ini /etc/icingaweb2/modules/icingadb/*.ini
sed -i 's/^Listen 80$/Listen 127.0.0.1:8080/' /etc/httpd/conf/httpd.conf
install -d /run/php-fpm /run/httpd
httpd -t
php-fpm -t
start php-fpm php-fpm --nodaemonize
start apache httpd -DFOREGROUND
base=http://127.0.0.1:8080/icingaweb2
wait_for 'Icinga Web login' curl -fsS "$base/authentication/login"
curl -fsSL -c "$work/cookies" "$base/authentication/login" -o "$work/login.html" \
    -w 'Login page: HTTP %{http_code} %{url_effective}\n' > "$work/web.log"
python3 - "$work/login.html" "$web_password" > "$work/login-data" <<'PY'
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import urlencode

class LoginForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = None
        self.forms = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.fields = {}
        if tag == 'input' and self.fields is not None and attrs.get('name'):
            self.fields[attrs['name']] = attrs.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'form' and self.fields is not None:
            self.forms.append(self.fields)
            self.fields = None

parser = LoginForm()
parser.feed(Path(sys.argv[1]).read_text(encoding='utf-8'))
form = next((form for form in parser.forms if 'username' in form and 'password' in form), None)
if form is None:
    sys.exit(f'Icinga Web login form missing; forms contained fields {[list(form) for form in parser.forms]}')
form.update(username='stack-test', password=sys.argv[2])
print(urlencode(form), end='')
PY
curl -fsSL -b "$work/cookies" -c "$work/cookies" --data-binary "@$work/login-data" \
    "$base/authentication/login" -o "$work/login-result.html" \
    -w 'Login response: HTTP %{http_code} %{url_effective}\n' >> "$work/web.log"
curl -fsSL -b "$work/cookies" "$base/icingadb/hosts" -o "$work/hosts.html" \
    -w 'Hosts page: HTTP %{http_code} %{url_effective}\n' >> "$work/web.log"
if ! grep -Fq 'stack-smoke-host' "$work/hosts.html"; then
    python3 - "$work/hosts.html" <<'PY' >> "$work/web.log"
from html.parser import HTMLParser
from pathlib import Path
import sys

class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []

    def handle_data(self, data):
        if data.strip():
            self.text.append(data.strip())

page = PageText()
page.feed(Path(sys.argv[1]).read_text(encoding='utf-8'))
print('Web page did not display the test host.')
print(' '.join(page.text)[-2000:])
PY
    exit 1
fi
echo 'PASS: Icinga Web authenticated and Icinga DB Web displayed the test host'
