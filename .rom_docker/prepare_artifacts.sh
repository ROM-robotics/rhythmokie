#!/usr/bin/env bash
set -euo pipefail

# Optional cache seeding only. Dependencies and models are already installed in the image.
source_root="${RHYTHMOKIE_SOURCE_ROOT:-/workspace}"
download_root="${RHYTHMOKIE_DOWNLOAD_ROOT:-/downloads}"
image_assets="${RHYTHMOKIE_IMAGE_ASSETS:-/opt/rhythmokie-assets}"
builder_python="${RHYTHMOKIE_BUILDER_PYTHON:-/opt/venv/bin/python}"
case "${1:-appimage}" in
    portable|appimage) ;;
    *) echo 'Usage: prepare_artifacts.sh [portable|appimage]' >&2; exit 2 ;;
esac
"$builder_python" "$source_root/.rom_docker/artifacts.py" seed \
    --source "$source_root" --image-assets "$image_assets" --downloads "$download_root"
