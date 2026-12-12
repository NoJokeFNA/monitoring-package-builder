# syntax=docker/dockerfile:1
FROM archlinux:base-devel
ARG NRPE_CA_SHA256=none
COPY scripts/install-ca-certificate.sh /opt/nrpe/scripts/
RUN --mount=type=secret,id=nrpe_ca_cert \
    bash /opt/nrpe/scripts/install-ca-certificate.sh /run/secrets/nrpe_ca_cert "$NRPE_CA_SHA256" \
    && pacman -Syu --noconfirm --needed apache php php-intl \
    && pacman -Scc --noconfirm
COPY scripts/build-icinga-web-arch.sh /opt/nrpe/scripts/
COPY LICENSE /opt/nrpe/BUILD-RECIPE-MIT.txt
ENTRYPOINT ["bash", "/opt/nrpe/scripts/build-icinga-web-arch.sh"]
