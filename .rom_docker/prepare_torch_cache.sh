#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python="${RHYTHMOKIE_HOST_PYTHON:-python3}"
cache_root="${RHYTHMOKIE_TORCH_CACHE_ROOT:-$project_root/.rom_docker/torch-wheels}"
if [[ $# -gt 0 ]]; then
    targets=("$@")
else
    targets=(ubuntu22 ubuntu26)
fi
for target in "${targets[@]}"; do
    case "$target" in
        ubuntu22|ubuntu26) ;;
        *) echo "Usage: prepare_torch_cache.sh [ubuntu22|ubuntu26 ...]" >&2; exit 2 ;;
    esac
done

run_prepare() {
    local target="$1"
    local cache="$2"
    if "$python" -m pip --version >/dev/null 2>&1; then
        "$python" "$project_root/.rom_docker/install_torch.py" \
            --prepare-only --cache "$cache"
        return
    fi
    if ! command -v docker >/dev/null 2>&1; then
        echo "No pip on host and Docker is unavailable; install pip or build a builder image first." >&2
        exit 2
    fi
    local tag=22.04
    if [[ "$target" == ubuntu26 ]]; then
        tag=26.04
    fi
    local image=""
    local candidate
    for candidate in \
        "romrobotics/rhythmokie_builder:$tag" \
        romrobotics/rhythmokie_builder:26.04 \
        romrobotics/rhythmokie_builder:22.04; do
        if docker image inspect "$candidate" >/dev/null 2>&1; then
            image="$candidate"
            break
        fi
    done
    if [[ -z "$image" ]]; then
        echo "No romrobotics/rhythmokie_builder image found; build a builder image first." >&2
        exit 2
    fi
    docker run --rm --network host \
        --user "$(id -u):$(id -g)" \
        --mount "type=bind,source=$project_root,target=$project_root" \
        --entrypoint /opt/venv/bin/python \
        "$image" "$project_root/.rom_docker/install_torch.py" \
        --prepare-only --cache "$cache"
}

# Reuse wheels left by an older build in /tmp before downloading anything.
if [[ -d /tmp/torch-wheels ]]; then
    for target in "${targets[@]}"; do
        mkdir -p "$cache_root/$target"
        find /tmp/torch-wheels -maxdepth 1 -type f \
            \( -name '*.whl' -o -name '*.whl.part' -o -name '*-index.html' \) \
            -exec cp -an {} "$cache_root/$target/" \;
    done
fi

first="${targets[0]}"
mkdir -p "$cache_root/$first"
run_prepare "$first" "$cache_root/$first"
for target in "${targets[@]:1}"; do
    mkdir -p "$cache_root/$target"
    find "$cache_root/$target" -maxdepth 1 -type f ! -name '.gitkeep' -delete
    cp -a "$cache_root/$first/." "$cache_root/$target/"
    echo "Copied verified wheel cache to $cache_root/$target"
done
