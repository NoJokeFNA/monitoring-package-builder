#!/usr/bin/env bash
# Sourced by the native Icinga build and integration scripts.
. /etc/os-release
el_major=${VERSION_ID%%.*}
case "$ID" in
    ol) el_platform=oraclelinux ;;
    almalinux|rocky) el_platform=$ID ;;
    *) printf 'Unsupported Icinga platform: %s\n' "$ID" >&2; exit 1 ;;
esac
[[ "$(uname -m)" == x86_64 ]]
[[ "$el_major" =~ ^(9|10)$ || "$el_platform$el_major" == oraclelinux8 ]]
