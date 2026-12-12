# syntax=docker/dockerfile:1
ARG ORACLE_MAJOR=9
ARG EL_IMAGE=oraclelinux
FROM ${EL_IMAGE}:${ORACLE_MAJOR}
ARG ORACLE_MAJOR
ARG EPEL_RELEASE=oracle-epel-release-el${ORACLE_MAJOR}
ARG NRPE_CA_SHA256=none
COPY scripts/install-ca-certificate.sh /opt/nrpe/scripts/
RUN --mount=type=secret,id=nrpe_ca_cert \
    bash /opt/nrpe/scripts/install-ca-certificate.sh /run/secrets/nrpe_ca_cert "$NRPE_CA_SHA256" \
    && dnf -y --refresh install createrepo_c "$EPEL_RELEASE" openssl python3 /usr/sbin/runuser \
    && case "$ORACLE_MAJOR" in \
        8) dnf -y module enable php:8.2 redis:6 mariadb:10.11 ;; \
        9) dnf -y module enable php:8.3 ;; \
       esac
COPY scripts/integration-test-icinga-stack-oraclelinux9.sh scripts/icinga-el-platform.sh /opt/nrpe/scripts/
ENTRYPOINT ["bash", "/opt/nrpe/scripts/integration-test-icinga-stack-oraclelinux9.sh"]
