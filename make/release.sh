#!/usr/bin/env bash
# nmr-input artifact and publication phases; the shipped operation owns effects.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
[[ $# == 4 ]] || { printf '%s\n' 'Usage: release.sh {build|prepare|publish} ENDPOINT WHEELHOUSE TAG_OR_ARTIFACTS' >&2; exit 2; }
action=$1
export NMR_SELECTED_DOCKER_ENDPOINT=$2 REPRO_WHEELHOUSE=$3 GH_HOST=github.com
selection=$4
acquisition=${HUB_RELEASE_ROOT:?Run through make}
tools=$acquisition/tools
if [[ $action == build || $action == prepare ]]; then
    bash "$tools/test.sh" "$root" "$NMR_SELECTED_DOCKER_ENDPOINT" minimum source-access 'test_source_access.py' 1
fi
source "$tools/container_operation.sh"
if [[ $action == publish ]]; then
    operation_begin --host --exclusive "$root" "package-$action" package release.json
else
    operation_begin --exclusive "$root" "package-$action" package release.json
fi
run=$operation_record_run
mkdir -m 700 -- "$run/outputs"
operation_call 'inspect source cleanliness' 30 stdio git -C "$root" status --porcelain > "$run/inputs/source-status"
if [[ $action != build && -s $run/inputs/source-status ]]; then
    printf '%s\n' 'Release preparation and publication require a clean committed checkout.' >&2
    exit 2
fi
repository=
if [[ $action != build ]]; then
    operation_call 'inspect release repository' 30 stdio git -C "$root" remote get-url --push --all origin > "$run/inputs/push-urls"
    repository=$(env PYTHONPATH="$acquisition" python3 -S -B "$root/infrastructure/release.py" repository "$run/inputs/push-urls")
fi

release_source_unchanged() {
    operation_call 'recheck release cleanliness' 30 stdio git -C "$root" status --porcelain > "$run/inputs/final-source-status"
    operation_call 'recheck release revision' 30 stdio git -C "$root" rev-parse --verify HEAD > "$run/inputs/final-revision"
    if [[ -s $run/inputs/final-source-status ]] || ! cmp -s "$run/inputs/final-revision" <(printf '%s\n' "$operation_source_revision"); then
        printf '%s\n' 'Source changed during release qualification or publication admission.' >&2
        return 2
    fi
}

case $action in
    build|prepare)
        artifact_source=$run/outputs/worker-artifacts
        mkdir -m 700 -- "$artifact_source"
        tag=
        if [[ $action == prepare ]]; then tag=$selection; fi
        operation_call 'admit release policy before qualification' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$root/infrastructure/release.py" intent "$root" "$tag"
        operation_call 'retain minimum-runtime qualification' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$root/infrastructure/release.py" minimum "$root" "$run" "$NMR_SELECTED_DOCKER_ENDPOINT"
        source "$tools/test.sh"
        test_worker package package 'test_*.py' 1 > "$run/logs/package-client.log" 2>&1
        operation_remove "$operation_container"
        captured=$run/inputs/repository
        operation_call 'select prepared lightweight environment' 30 stdio python3 -I -S -B \
            "$acquisition/hub/image_build.py" selected-image "$root" contracts "$NMR_SELECTED_DOCKER_ENDPOINT" > "$run/inputs/contracts-image.id"
        read -r contracts_image < "$run/inputs/contracts-image.id"
        operation_call 'admit package release intent' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$captured/infrastructure/release.py" prepare "$captured" "$run/outputs" \
            "$operation_source_revision" "$tag" "$repository" "$run/inputs/source-status" "$contracts_image"
        operation_call 'capture qualified artifact files' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$captured/infrastructure/release.py" capture "$run/outputs" "$artifact_source"
        scientific_log=$operation_log_directory/stderr.log
        operation_host_identity "$run/inputs/hub" "$contracts_image" /usr/local/bin/python "$(id -u)" "$(id -g)"
        operation_run untimed --pull never --network none --read-only --user "$operation_host_uid:$operation_host_gid" \
            --cap-drop ALL --security-opt no-new-privileges --pids-limit 128 --memory 512m --cpus 1 \
            --tmpfs /tmp:rw,nosuid,nodev,size=256m --env HOME=/tmp --env PYTHONDONTWRITEBYTECODE=1 \
            --mount "type=bind,src=$captured/containers/package/run.py,dst=/run_package.py,readonly" \
            --mount "type=bind,src=$run/outputs/artifacts,dst=/artifacts,readonly" \
            --entrypoint /usr/local/bin/python "$contracts_image" -B /run_package.py contracts > "$run/logs/contracts-client.log" 2>&1
        operation_call 'assemble qualification evidence' 30 stdio cat "$run/inputs/minimum-runtime.log" \
            "$scientific_log" "$operation_log_directory/stderr.log" \
            > "$run/inputs/qualification.log"
        operation_call 'seal qualified artifacts' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$captured/infrastructure/release.py" qualify "$captured" "$run/outputs" "$run/inputs/qualification.log"
        if [[ $action == prepare ]]; then release_source_unchanged; fi
        printf -v operation_success 'Qualified artifacts: %s/outputs\n' "${run%.in-progress}"
        ;;
    publish)
        operation_call --controller 'capture publication source' untimed stdio \
            bash -c 'trap "" HUP INT TERM; exec "$@"' bash \
            python3 -I -S -B "$acquisition/hub/image_build.py" source "$root" "$run"
        captured=$run/inputs/repository
        tag=$REPRO_TAG
        snapshot=$run/inputs/candidate
        operation_call 'admit reviewed release candidate' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$captured/infrastructure/release.py" admit "$captured" "$selection" "$snapshot" \
            "$operation_source_revision" "$tag" "$repository"
        operation_call 'list existing releases' 120 stdio gh api --paginate --slurp "repos/$repository/releases" > "$run/inputs/releases.json"
        operation_call 'inspect existing release tag' 120 stdio git -C "$root" ls-remote --tags \
            "https://github.com/$repository.git" "refs/tags/$tag" > "$run/inputs/tags"
        operation_call 'admit remote publication state' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$captured/infrastructure/release.py" remote "$run/inputs/releases.json" "$run/inputs/tags" "$tag" \
            "$operation_source_revision" "$snapshot" > "$run/inputs/publication-state"
        read -r publication_state < "$run/inputs/publication-state"
        release_source_unchanged
        if [[ $publication_state == new ]]; then
            operation_call --effect 'publish immutable release tag' 120 stdio git -C "$root" push origin "$operation_source_revision:refs/tags/$tag"
            operation_effect_pending=false
            assets=("$snapshot"/artifacts/* "$snapshot/qualification.log")
            operation_call --effect 'create reviewed release draft' 120 stdio gh release create "$tag" --repo "$repository" \
                --verify-tag --draft --title "nmr-input ${tag#v}" --notes-file "$snapshot/release-notes.md" "${assets[@]}"
            operation_effect_pending=false
        fi
        operation_call 'read back release assets' 120 stdio gh release download "$tag" --repo "$repository" --dir "$snapshot/downloaded"
        operation_call 'verify downloaded release bytes' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B "$captured/infrastructure/release.py" download "$snapshot"
        if [[ $publication_state == new ]]; then
            operation_call --effect 'publish verified release' 120 stdio gh release edit "$tag" --repo "$repository" --draft=false
            operation_effect_pending=false
        fi
        if ! operation_call 'update published package listing' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
            "$captured/infrastructure/release.py" listing "$snapshot" "$root"; then
            printf 'Release %s is public, but updating the local listing failed. Retry this publish/release command to verify the release and repair the listing. Retained listing: %q\n' \
                "$tag" "$snapshot/artifacts/nmr_input-${tag#v}-simple.html" >&2
            printf 'Retry: make -C %q publish/release TAG=%q ARTIFACTS=%q\n' "$root" "$tag" "$selection" >&2
            exit 2
        fi
        printf 'Verified public release %s %s. Commit simple/nmr-input.html.\n' "$repository" "$tag" >&2
        ;;
    *) printf 'Unknown package action: %s\n' "$action" >&2; exit 2 ;;
esac
