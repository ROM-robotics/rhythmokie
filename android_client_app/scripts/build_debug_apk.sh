#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
image="${ANDROID_BUILDER_IMAGE:-romrobotics/android_app_builder:ubuntu22.04}"
cache_root="${ANDROID_BUILD_CACHE:-$project_root/.build-cache}"
network="${ANDROID_BUILD_NETWORK:-host}"

mkdir -p "$cache_root/gradle" "$cache_root/android" "$project_root/build"

docker run --rm --network "$network" \
    -e GRADLE_USER_HOME=/cache/gradle \
    -e ANDROID_USER_HOME=/cache/android \
    -v "$project_root":/workspace \
    -v "$cache_root":/cache \
    -w /workspace \
    "$image" \
    bash -lc './gradlew --no-daemon assembleDebug'

apk="$project_root/app/build/outputs/apk/debug/app-debug.apk"
if [[ ! -f "$apk" ]]; then
    echo "Debug APK was not produced: $apk" >&2
    exit 1
fi
target="$project_root/build/RhythmokieClient-debug.apk"
cp "$apk" "$target"
echo "Debug APK: $target"
