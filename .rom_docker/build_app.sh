#!/usr/bin/env bash
set -euo pipefail

source_root="${RHYTHMOKIE_SOURCE_ROOT:-/workspace}"
build_root="${RHYTHMOKIE_BUILD_ROOT:-/build}"
download_root="${RHYTHMOKIE_DOWNLOAD_ROOT:-/downloads}"
image_assets="${RHYTHMOKIE_IMAGE_ASSETS:-/opt/rhythmokie-assets}"
build_python="${RHYTHMOKIE_BUILDER_PYTHON:-/opt/venv/bin/python}"
build_mode="${1:-appimage}"
case "$build_mode" in
    portable|appimage) ;;
    *) echo 'Usage: build_app.sh [portable|appimage]' >&2; exit 2 ;;
esac
if [[ "$(uname -m)" != x86_64 ]]; then
    echo 'This build currently targets Linux x86_64.' >&2
    exit 2
fi

if [[ ! -x "$build_python" ]]; then
    echo 'The preinstalled builder virtual environment is missing. Rebuild the Docker image.' >&2
    exit 2
fi
"$build_python" "$source_root/.rom_docker/artifacts.py" verify \
    --source "$source_root" --image-assets "$image_assets"

mkdir -p "$build_root" "$download_root"
export PIP_CACHE_DIR="$download_root/pip"
export PYINSTALLER_CONFIG_DIR="$download_root/pyinstaller"
export XDG_CACHE_HOME="$download_root/xdg"
export QT_QPA_PLATFORM=offscreen
export PIP_NO_INDEX=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
if [[ "$build_mode" == appimage ]]; then
    "$build_python" "$source_root/.rom_docker/artifacts.py" seed \
        --source "$source_root" --image-assets "$image_assets" --downloads "$download_root"
fi
work_directory="$(mktemp -d "$build_root/.packaging-work.XXXXXX")"
trap 'rm -rf -- "$work_directory"' EXIT
mkdir -p "$work_directory/source/src"
cp -a "$source_root/src/rhythmokie" "$work_directory/source/src/"
cp "$source_root/pyproject.toml" "$source_root/README.md" "$source_root/LICENSE" \
    "$work_directory/source/"

# Source is fresh; modules are already installed in the builder image.
export PYTHONPATH="$work_directory/source/src"

"$build_python" "$source_root/.rom_docker/collect_nvidia_licenses.py" \
    --output "$work_directory/nvidia-licenses"
collector_args=()
for package in librosa scipy sklearn numba llvmlite yt_dlp openunmix julius dora uvr6 onnxruntime einops beartype rotary_embedding_torch ml_collections onnx onnx2pytorch natsort yaml matchering samplerate soxr resampy spafe tqdm; do
    collector_args+=(--collect-all "$package")
done
"$build_python" -m PyInstaller \
    --noconfirm --clean --onedir --name rhythmokie \
    --distpath "$build_root/portable" \
    --workpath "$work_directory/pyinstaller" --specpath "$work_directory" \
    --paths "$work_directory/source/src" \
    --hidden-import rhythmokie.worker \
    --hidden-import rhythmokie.engine.spleeter_separation \
    --hidden-import rhythmokie.stream \
    --hidden-import rhythmokie.qr \
    --hidden-import rhythmokie.ui.stream_tab \
    --hidden-import rhythmokie.ui.about_tab \
    --hidden-import rhythmokie.ui.support_tab \
    --hidden-import rhythmokie.share \
    --hidden-import rhythmokie.ui.share_tab \
    --hidden-import uvr6.cli \
    --exclude-module torch \
    --exclude-module torchaudio \
    --exclude-module torchvision \
    --exclude-module nvidia \
    --exclude-module triton \
    --add-binary '/usr/bin/ffmpeg:.' --add-binary '/usr/bin/ffprobe:.' \
    --add-data '/usr/share/fonts/truetype/padauk:rhythmokie/resources/fonts' \
    --add-data '/usr/share/doc/fonts-sil-padauk/copyright:rhythmokie/resources/licenses/padauk' \
    --add-data '/usr/share/doc/ffmpeg/copyright:rhythmokie/resources/licenses/ffmpeg' \
    --add-data "$source_root/LICENSE:rhythmokie/resources/licenses/rhythmokie" \
    --add-data "$work_directory/nvidia-licenses:rhythmokie/resources/licenses/nvidia" \
    --add-data "$source_root/src/rhythmokie/resources/uvr_models.json:rhythmokie/resources" \
    --add-data "$source_root/src/rhythmokie/resources/gpu_support.json:rhythmokie/resources" \
    --add-data "$source_root/src/rhythmokie/resources/spleeter_models.json:rhythmokie/resources" \
    --add-data "$source_root/src/rhythmokie/resources/rhythmokie.png:rhythmokie/resources" \
    --add-data "$image_assets/models/spleeter:rhythmokie/resources/models/spleeter" \
    "${collector_args[@]}" "$work_directory/source/src/rhythmokie/__main__.py"

portable_root="$build_root/portable/rhythmokie"
"$build_python" "$source_root/.rom_docker/prune_bundle.py" "$portable_root/_internal"
"$portable_root/rhythmokie" --version
"$portable_root/rhythmokie" --worker --help >/dev/null
"$build_python" -c \
    'import importlib.metadata as m; print("\n".join(sorted(d.metadata.get("Name", "unknown") + "==" + d.version for d in m.distributions())))' \
    > "$build_root/installed-packages.txt"
target_os_slug="$("$build_python" "$source_root/.rom_docker/artifacts.py" target-os --slug)"
if [[ -z "$target_os_slug" ]]; then
    echo 'Could not determine the build target OS name.' >&2
    exit 2
fi
app_version="$("$build_python" "$source_root/.rom_docker/artifacts.py" version --source "$source_root")"
if [[ -z "$app_version" ]]; then
    echo 'Could not determine the application version from git tags.' >&2
    exit 2
fi
"$build_python" "$source_root/.rom_docker/artifacts.py" target-os \
    > "$portable_root/build-info.json"

if [[ "$build_mode" == portable ]]; then
    echo "Build target OS: $target_os_slug"
    echo "App version: $app_version"
    echo "Portable application: $portable_root/rhythmokie"
    exit 0
fi

appdir="$build_root/Rhythmokie.AppDir"
mkdir -p "$appdir/usr/bin" "$appdir/usr/share/applications" \
    "$appdir/usr/share/icons/hicolor/scalable/apps" \
    "$appdir/usr/share/icons/hicolor/256x256/apps"
# Replace the generated application bundle on a rebuild, keeping mounted artifacts cached.
if [[ -d "$appdir/usr/bin/rhythmokie" ]]; then
    rm -rf -- "$appdir/usr/bin/rhythmokie"
fi
cp -a "$portable_root" "$appdir/usr/bin/rhythmokie"
install -m 755 "$source_root/.rom_docker/AppRun" "$appdir/AppRun"
install -m 644 "$source_root/.rom_docker/rhythmokie.desktop" "$appdir/rhythmokie.desktop"
install -m 644 "$source_root/.rom_docker/rhythmokie.desktop" "$appdir/usr/share/applications/"
install -m 644 "$source_root/.rom_docker/rhythmokie.svg" "$appdir/rhythmokie.svg"
install -m 644 "$source_root/.rom_docker/rhythmokie.svg" \
    "$appdir/usr/share/icons/hicolor/scalable/apps/"
install -m 644 "$source_root/.rom_docker/rhythmokie.png" "$appdir/rhythmokie.png"
install -m 644 "$source_root/.rom_docker/rhythmokie.png" \
    "$appdir/usr/share/icons/hicolor/256x256/apps/rhythmokie.png"
ln -sfn rhythmokie.png "$appdir/.DirIcon"

appimage_name="Rhythmokie-${target_os_slug}-${app_version}-x86_64.AppImage"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 \
    "$download_root/appimagetool-x86_64.AppImage" \
    --no-appstream \
    --runtime-file "$download_root/runtime-x86_64" \
    "$appdir" "$work_directory/$appimage_name"
mv -f "$work_directory/$appimage_name" "$build_root/$appimage_name"
echo "Build target OS: $target_os_slug"
echo "App version: $app_version"
echo "AppImage: $build_root/$appimage_name"
