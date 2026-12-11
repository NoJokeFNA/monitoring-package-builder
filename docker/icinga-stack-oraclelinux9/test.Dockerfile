# syntax=docker/dockerfile:1
FROM oraclelinux:9
ARG NRPE_CA_SHA256=none
COPY scripts/install-ca-certificate.sh /opt/nrpe/scripts/
RUN --mount=type=secret,id=nrpe_ca_cert \
    bash /opt/nrpe/scripts/install-ca-certificate.sh /run/secrets/nrpe_ca_cert "$NRPE_CA_SHA256" \
    && dnf -y --refresh install createrepo_c oracle-epel-release-el9 openssl python3 \
    && dnf -y module enable php:8.3
COPY scripts/integration-test-icinga-stack-oraclelinux9.sh /opt/nrpe/scripts/
ENTRYPOINT ["bash", "/opt/nrpe/scripts/integration-test-icinga-stack-oraclelinux9.sh"]
