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
"$python" "$project_root/.rom_docker/install_torch.py" \
    --prepare-only --cache "$cache_root/$first"
for target in "${targets[@]:1}"; do
    mkdir -p "$cache_root/$target"
    cp -a "$cache_root/$first/." "$cache_root/$target/"
    "$python" "$project_root/.rom_docker/install_torch.py" \
        --prepare-only --cache "$cache_root/$target"
done
