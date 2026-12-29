#!/bin/sh
set -eu

runner_socket=${CONTRACTGUARD_DOCKER_SOCKET:-/var/run/docker.sock}
if [ -z "${CONTRACTGUARD_DOCKER_SOCKET:-}" ] && [ -S "$HOME/.docker/run/docker.sock" ]; then
    runner_socket="$HOME/.docker/run/docker.sock"
fi
case "$runner_socket" in
    /*) ;;
    *) printf '%s\n' 'A local absolute Docker socket path is required.' >&2; exit 1 ;;
esac
if [ ! -S "$runner_socket" ]; then
    printf '%s\n' 'A local Docker socket is required.' >&2
    exit 1
fi

context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
cp infra/m2/Dockerfile "$context/Dockerfile"
uv export --locked --no-default-groups --group fixture --no-emit-project \
    --no-header --format requirements-txt --output-file "$context/requirements.txt" >/dev/null
unset DOCKER_CONTEXT DOCKER_HOST
lock_sha=$(shasum -a 256 uv.lock | cut -d ' ' -f 1)
recipe_sha=$(shasum -a 256 infra/m2/Dockerfile | cut -d ' ' -f 1)
docker --host "unix://$runner_socket" build --tag contractguard-runner:m2 \
    --label "org.contractguard.lock-sha256=$lock_sha" \
    --label "org.contractguard.recipe-sha256=$recipe_sha" "$context"
