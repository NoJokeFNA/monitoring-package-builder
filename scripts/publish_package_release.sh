#!/usr/bin/env bash
set -Eeuo pipefail
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ && "$GITHUB_RUN_NUMBER" =~ ^[0-9]+$ ]]
tag="build-${GITHUB_RUN_NUMBER}-${COMMIT:0:12}"
assets=(*)

if ! gh release view "$tag" >/dev/null 2>&1; then
    gh release create "$tag" --draft --latest=false --target "$COMMIT" \
        --title "Monitoring Package Builder build $GITHUB_RUN_NUMBER" --notes-file RELEASE_NOTES.md
fi

release="$(gh release view "$tag" --json isDraft,targetCommitish,assets)"
[[ "$(jq -r '.targetCommitish' <<< "$release")" == "$COMMIT" ]]
if [[ "$(jq -r '.isDraft' <<< "$release")" == true ]]; then
    for asset in "${assets[@]}"; do
        if ! jq -e --arg name "$asset" '.assets | any(.name == $name)' <<< "$release" >/dev/null; then
            gh release upload "$tag" "$asset"
        fi
    done
fi

received="$(mktemp -d)"
trap 'rm -rf -- "$received"' EXIT
gh release download "$tag" --dir "$received" --pattern '*'
[[ "$(find "$received" -mindepth 1 -maxdepth 1 -printf '%f\n' | LC_ALL=C sort)" \
    == "$(printf '%s\n' "${assets[@]}" | LC_ALL=C sort)" ]]
for asset in "${assets[@]}"; do
    cmp -- "$asset" "$received/$asset"
done
(cd "$received" && sha256sum --strict -c SHA256SUMS)

if [[ "$(jq -r '.isDraft' <<< "$release")" == true ]]; then
    current_master="$(gh api "repos/$GH_REPO/git/ref/heads/master" --jq .object.sha)"
    latest=false
    if [[ "$current_master" == "$COMMIT" ]]; then latest=true; fi
    gh release edit "$tag" --draft=false --latest="$latest"
fi
[[ "$(gh api "repos/$GH_REPO/git/ref/tags/$tag" --jq '.object.sha')" == "$COMMIT" ]]
