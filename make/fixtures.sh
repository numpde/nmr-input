#!/usr/bin/env bash
# Fixed npm acquisition and specimen recipes use the shipped effect owners.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
acquisition=${HUB_RELEASE_ROOT:?Run through make}
tools=$acquisition/tools

if [[ ${1-} == npm-worker ]]; then
    [[ $# == 8 ]] || exit 2
    endpoint=$2 bootstrap=$3 node_image=$4 route=$5 frontend=$6 frontend_source=$7 receipt=$8
    source "$acquisition/acquisition_tool/owner.sh"
    install_fixture_dependencies() {
        local status
        local -a grants=(--read-only --cap-drop ALL --security-opt no-new-privileges
            --pids-limit 128 --cpus 2 --memory 2g --memory-swap 2g
            --tmpfs /tmp:rw,nosuid,nodev,size=1g --env HOME=/tmp
            --mount "type=bind,src=$frontend,dst=/opt/frontend"
            --mount "type=bind,src=$frontend_source,dst=/source,readonly" --workdir /opt/frontend --entrypoint /bin/sh)
        local -a application=(-eu -c 'cp -R /source/. /opt/frontend/; exec npm ci --ignore-scripts --omit=dev --cache /tmp/npm')
        acquisition_set_route "$route"
        acquisition_worker online status "$node_image" grants application
        return "$status"
    }
    acquisition_scope --endpoint "$endpoint" --bootstrap-image "$bootstrap" --retired-receipt "$receipt" -- install_fixture_dependencies
    exit 0
fi

[[ $# == 4 ]] || { printf '%s\n' 'Usage: fixtures.sh {image|write} ENDPOINT ROUTE FRONTEND_SOURCE' >&2; exit 2; }
action=$1 route=$3 frontend=$4
export NMR_SELECTED_DOCKER_ENDPOINT=$2
source "$tools/container_operation.sh"
if [[ $action == image ]]; then
    operation_begin --exclusive "$root" build fixtures images.json
elif [[ $action == write ]]; then
    operation_begin --exclusive "$root" fixture-write fixtures specimens.json
else
    printf 'Unknown fixture action: %s\n' "$action" >&2
    exit 2
fi
run=$operation_record_run
operation_call --controller 'capture fixture recipe' untimed stdio \
    bash -c 'trap "" HUP INT TERM; umask 022; exec "$@"' bash \
    python3 -I -S -B "$acquisition/hub/image_build.py" source "$root" "$run"
captured=$run/inputs/repository
operation_call 'render fixture declarations' 30 stdio "${engine[@]}" compose --env-file /dev/null \
    --project-directory "$captured" -f "$captured/compose/images.yaml" config --no-path-resolution --format json > "$run/inputs/images.json"
operation_call 'project fixture image facts' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B "$captured/infrastructure/fixtures/run.py" facts "$run"
read -r node_reference < "$run/inputs/node-image"
read -r bootstrap_reference < "$run/inputs/python-image"
operation_call 'select acquired Node image' 30 stdio python3 -I -S -B \
    "$acquisition/hub/image_build.py" acquired-image "$root" "$NMR_SELECTED_DOCKER_ENDPOINT" "$node_reference" > "$run/inputs/node-image.id"
operation_call 'select acquired fixture bootstrap' 30 stdio python3 -I -S -B \
    "$acquisition/hub/image_build.py" acquired-image "$root" "$NMR_SELECTED_DOCKER_ENDPOINT" "$bootstrap_reference" > "$run/inputs/python-image.id"
read -r node_image < "$run/inputs/node-image.id"
read -r bootstrap < "$run/inputs/python-image.id"

if [[ $action == image ]]; then
    operation_call --controller 'capture pinned frontend recipe' untimed stdio \
        bash -c 'trap "" HUP INT TERM; exec "$@"' bash \
        env PYTHONPATH="$acquisition" python3 -S -B "$captured/infrastructure/fixtures/run.py" capture "$captured" "$frontend" "$run/inputs/frontend-source"
    mkdir -m 755 -- "$run/inputs/frontend"
    operation_call --controller --acquisition-receipt "$run/logs/npm.retired" 'acquire pinned npm selection' untimed stdio \
        bash "$captured/make/fixtures.sh" npm-worker "$NMR_SELECTED_DOCKER_ENDPOINT" "$bootstrap" "$node_image" \
        "$route" "$run/inputs/frontend" "$run/inputs/frontend-source" "$run/logs/npm.retired" > "$run/logs/npm.log" 2>&1
    operation_call 'read fixture Bake recipe' 30 stdio env --chdir="$captured" "${engine[@]}" buildx bake \
        -f "$captured/compose/images.yaml" --print fixtures > "$run/inputs/target.json"
    operation_call 'bind acquired npm context' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B "$captured/infrastructure/fixtures/run.py" plan "$run"
    source "$tools/image_build.sh"
    image_build_run fixtures
else
    cp -- "$run/inputs/images.json" "$run/inputs/test-profiles.json"
    source "$tools/image_build.sh"
    image_current_inputs fixtures
    operation_call 'select qualified fixture image' 30 stdio python3 -I -S -B \
        "$acquisition/hub/image_build.py" test-selection "$root" "$run" fixtures "$NMR_SELECTED_DOCKER_ENDPOINT"
    read -r fixture_image < "$run/inputs/test-image.id"
    # The selected Engine's default user namespace owns both application images.
    # Node has no Python; use the declared Python bootstrap for this mapping.
    operation_host_identity "$run/inputs/hub" "$bootstrap" /usr/local/bin/python "$(id -u)" "$(id -g)"
    operation_run untimed --pull never --network none --read-only --user "$operation_host_uid:$operation_host_gid" \
        --cap-drop ALL --security-opt no-new-privileges --pids-limit 64 --cpus 2 --memory 2g --memory-swap 2g \
        --tmpfs /tmp:rw,nosuid,nodev,noexec,size=128m,mode=1777 \
        --mount "type=bind,src=$captured/infrastructure/fixtures,dst=/generators,readonly" \
        --mount "type=bind,src=$captured/builds/fixtures/frontend.json,dst=/frontend.json,readonly" \
        --entrypoint node "$fixture_image" /generators/generate.mjs > "$run/logs/generator-client.log" 2>&1
    operation_call 'admit and publish generated specimens' 30 stdio env PYTHONPATH="$acquisition" python3 -S -B \
        "$captured/infrastructure/fixtures/run.py" write "$captured" "$root" "$operation_log_directory/stdout.log"
fi
