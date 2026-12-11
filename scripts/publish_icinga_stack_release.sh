#!/usr/bin/env bash
set -Eeuo pipefail

[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]]
archive=icinga-stack-ol9-x86_64.zip
tag="icinga-stack-ol9-build-${COMMIT:0:12}"

verify_assets() (
    cd "$1"
    [[ "$(find . -mindepth 1 -maxdepth 1 -printf '%f\n' | LC_ALL=C sort)" \
        == "$(printf '%s\n' SHA256SUMS "$archive" verification.json)" ]]
    [[ "$(wc -l < SHA256SUMS)" -eq 2 ]]
    grep -Eq '^([0-9a-f]{64})  icinga-stack-ol9-x86_64\.zip$' SHA256SUMS
    grep -Eq '^([0-9a-f]{64})  verification\.json$' SHA256SUMS
    sha256sum --strict --check SHA256SUMS
    jq -e --arg commit "$COMMIT" '
      .target == "icinga-stack-oraclelinux9" and .commit == $commit and
      .checks == {build: "passed", package: "passed", test: "passed"}
    ' verification.json > /dev/null
)

verify_assets .
if ! gh release view "$tag" > /dev/null 2>&1; then
    notes="Full Icinga stack for Oracle Linux 9 x86_64. The ZIP contains the RPMs, matching SRPMs, license notices, source provenance and package checksums. Verify the ZIP and test evidence with the attached SHA256SUMS.

The metapackage was installed in a fresh OL9 container. The test followed a monitored host through Icinga 2, Redis and MariaDB to an authenticated Icinga DB Web view.

[Installation guide](https://github.com/$GH_REPO/blob/$COMMIT/docs/icinga-stack-oraclelinux9.md)"
    gh release create "$tag" --draft --target "$COMMIT" --latest=false \
        --title "Full Icinga Stack for Oracle Linux 9 x86_64 (${COMMIT:0:12})" --notes "$notes"
fi

release="$(gh release view "$tag" --json isDraft,targetCommitish,assets)"
[[ "$(jq -r '.targetCommitish' <<< "$release")" == "$COMMIT" ]]
if [[ "$(jq -r '.isDraft' <<< "$release")" == true ]]; then
    for asset in "$archive" verification.json SHA256SUMS; do
        if ! jq -e --arg name "$asset" '.assets | any(.name == $name)' <<< "$release" > /dev/null; then
            gh release upload "$tag" "$asset"
        fi
    done
fi

received="$(mktemp -d)"
trap 'rm -rf -- "$received"' EXIT
gh release download "$tag" --dir "$received" --pattern '*'
verify_assets "$received"
if [[ "$(jq -r '.isDraft' <<< "$release")" == true ]]; then
    cmp -- SHA256SUMS "$received/SHA256SUMS"
    gh release edit "$tag" --draft=false --latest=false
fi
[[ "$(gh api "repos/$GH_REPO/git/ref/tags/$tag" --jq '.object.sha')" == "$COMMIT" ]]
