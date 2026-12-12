# syntax=docker/dockerfile:1
ARG ORACLE_MAJOR=9
ARG EL_IMAGE=oraclelinux
FROM ${EL_IMAGE}:${ORACLE_MAJOR}
ARG ORACLE_MAJOR
ARG NRPE_CA_SHA256=none
COPY scripts/install-ca-certificate.sh /opt/nrpe/scripts/
RUN --mount=type=secret,id=nrpe_ca_cert \
    bash /opt/nrpe/scripts/install-ca-certificate.sh /run/secrets/nrpe_ca_cert "$NRPE_CA_SHA256" \
    && dnf -y --refresh install cpio gcc gnupg2 golang gzip python3 rpm-build systemd-rpm-macros tar \
    && dnf clean all
COPY packaging/icinga-stack-oraclelinux9/ /opt/nrpe/packaging/
COPY LICENSE /opt/nrpe/packaging/BUILD-RECIPE-MIT.txt
COPY scripts/build-icinga-stack-oraclelinux9.sh scripts/icinga-el-platform.sh scripts/bootstrap-icinga-go.sh /opt/nrpe/scripts/
RUN if [ "$ORACLE_MAJOR" = 8 ]; then \
      bash /opt/nrpe/scripts/bootstrap-icinga-go.sh && dnf clean all; \
    fi
ENTRYPOINT ["bash", "/opt/nrpe/scripts/build-icinga-stack-oraclelinux9.sh"]
