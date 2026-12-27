"""Build a native Windows portable ZIP; source/library/model caches are never copied."""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
FFMPEG_VERSION = "7.1.1"
FFMPEG_ARCHIVE = f"ffmpeg-{FFMPEG_VERSION}-full_build.zip"
FFMPEG_URL = (
    f"https://github.com/GyanD/codexffmpeg/releases/download/{FFMPEG_VERSION}/{FFMPEG_ARCHIVE}"
)
# Published installer hash: microsoft/winget-pkgs, Gyan.FFmpeg 7.1.1 x64.
FFMPEG_SHA256 = "d760e1b3574402ed18b4865851f87d87e73965a982e6453212df8621fed1c508"
FONT_REVISION = "306e1a9b83343829f62f6720103c9d86d86a262d"
FONT_URL = f"https://raw.githubusercontent.com/silnrsi/font-padauk/{FONT_REVISION}/"
FONT_FILES = {
    "references/Padauk-Regular.ttf": (
        "3dd5406194518d903c423fc77822be4e8b6c9e6a75dfacda2eafc1a54e64cade"
    ),
    "references/Padauk-Bold.ttf": (
        "61aa2f322143229e477a3eeefdc157020ad8f477d9574685f73ecdcbe16fa0b5"
    ),
    "OFL.txt": "14f22e2d03a3064c2dd1deaa99c39d5d0335cb14bf61d50914e5a01167133687",
}
COLLECT_PACKAGES = (
    "librosa",
    "scipy",
    "sklearn",
    "numba",
    "llvmlite",
    "yt_dlp",
    "torch",
    "torchaudio",
    "nvidia",
    "openunmix",
    "julius",
    "dora",
    "uvr6",
    "onnxruntime",
    "einops",
    "beartype",
    "rotary_embedding_torch",
    "ml_collections",
    "onnx",
    "onnx2pytorch",
    "natsort",
    "yaml",
    "matchering",
    "samplerate",
    "soxr",
    "resampy",
    "spafe",
)


def project_version(source: Path) -> str:
    """Resolve the current or nearest git tag using the shared build helper."""
    helper = source / ".rom_docker" / "artifacts.py"
    spec = importlib.util.spec_from_file_location(
        "rhythmokie_build_artifacts", helper
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Missing version helper: {helper}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.project_version(source)


def windows_artifact_name(version: str) -> str:
    return f"Rhythmokie-Windows-{version}-x86_64.zip"


def executable_name(version: str) -> str:
    return f"Rhythmokie-{version}.exe"


def rename_bundle_executable(bundle: Path, version: str) -> Path:
    original = bundle / "Rhythmokie.exe"
    target = bundle / executable_name(version)
    if original == target:
        if not target.is_file():
            raise RuntimeError(f"Missing Windows executable: {target}")
        return target
    if original.is_file():
        original.replace(target)
    if not target.is_file():
        raise RuntimeError(f"Missing Windows executable: {target}")
    return target


def file_digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def download_verified(url: str, target: Path, expected: str) -> Path:
    """Reuse only verified downloads and publish completed files atomically."""
    if target.is_file() and file_digest(target) == expected:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Rhythmokie-build/0.1"})
        with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:
            shutil.copyfileobj(response, out)
        if file_digest(partial) != expected:
            raise RuntimeError(f"Downloaded artifact failed SHA-256 verification: {target.name}")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def prepare_resources(cache: Path) -> Path:
    resources = cache / "resources"
    binaries, fonts, licenses = (resources / name for name in ("bin", "fonts", "licenses"))
    for directory in (binaries, fonts, licenses):
        directory.mkdir(parents=True, exist_ok=True)
    archive = download_verified(FFMPEG_URL, cache / FFMPEG_ARCHIVE, FFMPEG_SHA256)
    prefix = f"ffmpeg-{FFMPEG_VERSION}-full_build/"
    with zipfile.ZipFile(archive) as bundle:
        # Copy known members instead of extracting an archive into the workspace.
        for name in ("ffmpeg.exe", "ffprobe.exe"):
            with bundle.open(f"{prefix}bin/{name}") as stream, (binaries / name).open("wb") as out:
                shutil.copyfileobj(stream, out)
        notices = [
            name
            for name in bundle.namelist()
            if name.startswith(prefix)
            and Path(name).name.lower().startswith("license")
            and not name.endswith("/")
        ]
        if not notices:
            raise RuntimeError("The verified FFmpeg archive has no license notice.")
        for name in notices:
            (licenses / f"ffmpeg-{Path(name).name}").write_bytes(bundle.read(name))
    for name, expected in FONT_FILES.items():
        cached = download_verified(FONT_URL + name, cache / Path(name).name, expected)
        target = (fonts if name.endswith(".ttf") else licenses) / Path(name).name
        shutil.copy2(cached, target)
    (licenses / "third-party-sources.txt").write_text(
        f"FFmpeg {FFMPEG_VERSION}: {FFMPEG_URL}\n"
        f"FFmpeg source: https://github.com/FFmpeg/FFmpeg/tree/n{FFMPEG_VERSION}\n"
        f"Build/source configuration: https://github.com/GyanD/codexffmpeg\n"
        f"Padauk source: https://github.com/silnrsi/font-padauk/tree/{FONT_REVISION}\n",
        encoding="utf-8",
    )
    return resources


def prepare_uvr_models(cache: Path) -> Path:
    models = cache / "resources" / "models" / "uvr"
    subprocess.run(
        [
            sys.executable,
            str(PROJECT / ".rom_docker" / "prepare_uvr_assets.py"),
            "--source",
            str(PROJECT),
            "--destination",
            str(models),
        ],
        check=True,
    )
    return models


def prepare_spleeter_models(cache: Path) -> Path:
    models = cache / "resources" / "models" / "spleeter"
    subprocess.run(
        [
            sys.executable,
            str(PROJECT / ".rom_docker" / "prepare_spleeter_assets.py"),
            "--source",
            str(PROJECT),
            "--destination",
            str(models),
        ],
        check=True,
    )
    return models


def ensure_no_user_data(bundle: Path) -> None:
    forbidden_names = {"library.sqlite3", "user_lyrics.json", "lyrics.json", "chords.json"}
    bundled_model_paths = {
        ("rhythmokie", "resources", "models", "uvr"): {".ckpt"},
        ("rhythmokie", "resources", "models", "spleeter"): {".onnx"},
    }
    for path in bundle.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(bundle)
        parts = relative.parts
        if parts and parts[0] == "_internal":
            parts = parts[1:]
        suffix = path.suffix.lower()
        if path.name.lower() in forbidden_names:
            raise RuntimeError(f"User data or model checkpoint found in application bundle: {path}")
        allowed = any(
            parts[: len(prefix)] == prefix and suffix in suffixes
            for prefix, suffixes in bundled_model_paths.items()
        )
        # onnxruntime/onnx wheels ship small .onnx graphs as package data.
        library_onnx = suffix == ".onnx" and bool(parts) and parts[0] in {"onnx", "onnxruntime"}
        model_suffixes = {".ckpt", ".th", ".safetensors", ".onnx"}
        if (
            suffix in model_suffixes
            and not allowed
            and not library_onnx
        ) or suffix in {".lrc", ".sqlite3"}:
            raise RuntimeError(f"User data or model checkpoint found in application bundle: {path}")


def publish_zip(bundle: Path, output: Path, version: str) -> Path:
    ensure_no_user_data(bundle)
    target = output / windows_artifact_name(version)
    staging = target.with_name(target.name + ".part")
    try:
        with zipfile.ZipFile(staging, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(bundle.rglob("*")):
                if path.is_file():
                    archive.write(path, Path("Rhythmokie") / path.relative_to(bundle))
        staging.replace(target)
    finally:
        staging.unlink(missing_ok=True)
    checksum = file_digest(target)
    target.with_suffix(".zip.sha256").write_text(f"{checksum}  {target.name}\n", encoding="utf-8")
    return target


def build(source: Path, output: Path, cache: Path) -> Path:
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("Build this target using native 64-bit Windows and Python x64.")
    version = project_version(source)
    resources = prepare_resources(cache)
    uvr_models = prepare_uvr_models(cache)
    spleeter_models = prepare_spleeter_models(cache)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rhythmokie-windows-", dir=output) as temporary:
        work = Path(temporary)
        staging = work / "source"
        # Only application source is staged, never the repository root or user library.
        shutil.copytree(
            source / "src/rhythmokie",
            staging / "rhythmokie",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        icon = source / ".rom_docker" / "rhythmokie.ico"
        runtime_icon = source / "src/rhythmokie/resources/rhythmokie.png"
        if not icon.is_file():
            raise RuntimeError(f"Missing Windows application icon: {icon}")
        if not runtime_icon.is_file():
            raise RuntimeError(f"Missing runtime application icon: {runtime_icon}")
        args = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--name",
            "Rhythmokie",
            "--console",
            "--hide-console",
            "hide-early",
            "--icon",
            str(icon),
            "--distpath",
            str(output / "windows"),
            "--workpath",
            str(work / "pyinstaller"),
            "--specpath",
            str(work),
            "--paths",
            str(staging),
            "--hidden-import",
            "rhythmokie.worker",
            "--hidden-import",
            "rhythmokie.engine.spleeter_separation",
            "--hidden-import",
            "rhythmokie.stream",
            "--hidden-import",
            "rhythmokie.qr",
            "--hidden-import",
            "rhythmokie.ui.stream_tab",
            "--hidden-import",
            "rhythmokie.ui.about_tab",
            "--hidden-import",
            "rhythmokie.share",
            "--hidden-import",
            "rhythmokie.ui.share_tab",
        ]
        for name in ("ffmpeg.exe", "ffprobe.exe"):
            args += ["--add-binary", f"{resources / 'bin' / name}{os.pathsep}."]
        nvidia_licenses = work / "nvidia-licenses"
        subprocess.run(
            [
                sys.executable,
                str(source / ".rom_docker" / "collect_nvidia_licenses.py"),
                "--output",
                str(nvidia_licenses),
            ],
            check=True,
        )
        for path, destination in (
            (resources / "fonts", "rhythmokie/resources/fonts"),
            (resources / "licenses", "rhythmokie/resources/licenses/third-party"),
            (nvidia_licenses, "rhythmokie/resources/licenses/nvidia"),
            (source / "LICENSE", "rhythmokie/resources/licenses/rhythmokie"),
            (
                source / "src/rhythmokie/resources/uvr_models.json",
                "rhythmokie/resources",
            ),
            (
                source / "src/rhythmokie/resources/gpu_support.json",
                "rhythmokie/resources",
            ),
            (
                source / "src/rhythmokie/resources/spleeter_models.json",
                "rhythmokie/resources",
            ),
            (runtime_icon, "rhythmokie/resources"),
            (uvr_models, "rhythmokie/resources/models/uvr"),
            (spleeter_models, "rhythmokie/resources/models/spleeter"),
        ):
            args += ["--add-data", f"{path}{os.pathsep}{destination}"]
        for name in COLLECT_PACKAGES:
            args += ["--collect-all", name]
        args += [str(staging / "rhythmokie/__main__.py")]
        subprocess.run(args, check=True)
    bundle = output / "windows/Rhythmokie"
    subprocess.run(
        [
            sys.executable,
            str(source / ".rom_docker" / "prune_bundle.py"),
            str(bundle / "_internal"),
        ],
        check=True,
    )
    executable = rename_bundle_executable(bundle, version)
    environment = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONUTF8": "1"}
    for arguments in (["--version"], ["--worker", "--help"]):
        subprocess.run([str(executable), *arguments], check=True, env=environment, timeout=60)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        subprocess.run(
            [str(bundle / "_internal" / name), "-version"],
            check=True,
            timeout=30,
            stdout=subprocess.DEVNULL,
        )
    (bundle / "installed-packages.txt").write_text(
        "\n".join(
            sorted(
                f"{item.metadata.get('Name', 'unknown')}=={item.version}"
                for item in importlib.metadata.distributions()
            )
        )
        + "\n",
        encoding="utf-8",
    )
    (bundle / "README-Windows.txt").write_text(
        f"Extract this entire ZIP and run {executable.name}. "
        "Keep _internal beside the executable.\n"
        "Your library, downloaded lyrics/chords and song files are stored on your computer.\n"
        "Spleeter 2stems CPU vocal-removal weights are included and selected by default.\n"
        "UVR6 XLANCE MSR GPU model weights are also included.\n"
        "Third-party licenses: _internal/rhythmokie/resources/licenses.\n",
        encoding="utf-8",
    )
    (bundle / "build-info.json").write_text(
        json.dumps(
            {
                "platform": "Windows x86_64",
                "version": version,
                "python": platform.python_version(),
                "ffmpeg": FFMPEG_VERSION,
                "padauk_revision": FONT_REVISION,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return publish_zip(bundle, output, version)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT)
    parser.add_argument("--output", type=Path, default=PROJECT / "build")
    parser.add_argument("--cache", type=Path, default=PROJECT / ".rom_docker/dl/windows")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if args.prepare_only:
        print(prepare_resources(args.cache.resolve()))
    else:
        print(build(args.source.resolve(), args.output.resolve(), args.cache.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
