# syntax=docker/dockerfile:1
ARG ORACLE_MAJOR=9
FROM oraclelinux:${ORACLE_MAJOR}
ARG ORACLE_MAJOR
ARG NRPE_CA_SHA256=none
COPY scripts/install-ca-certificate.sh /opt/nrpe/scripts/
RUN --mount=type=secret,id=nrpe_ca_cert \
    bash /opt/nrpe/scripts/install-ca-certificate.sh /run/secrets/nrpe_ca_cert "$NRPE_CA_SHA256" \
    && dnf -y --refresh --enablerepo="ol${ORACLE_MAJOR}_codeready_builder" install \
        bison boost-devel cpio cmake flex gcc-c++ gnupg2 libedit-devel make \
        ninja-build openssl-devel python3 rpm-build systemd-devel systemd-rpm-macros \
    && dnf clean all
COPY packaging/icinga2-oraclelinux9/ /opt/nrpe/packaging/
COPY LICENSE /opt/nrpe/packaging/BUILD-RECIPE-MIT.txt
COPY scripts/build-icinga2-oraclelinux9.sh scripts/select_icinga_source.py /opt/nrpe/scripts/
ENTRYPOINT ["bash", "/opt/nrpe/scripts/build-icinga2-oraclelinux9.sh"]
