"""Validate the preinstalled builder and reuse its AppImage tools without network access."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

INPUTS = (
    "pyproject.toml",
    ".rom_docker/requirements-build.txt",
    ".rom_docker/constraints-cuda.txt",
    ".rom_docker/models.json",
    ".rom_docker/prepare_models.py",
    ".rom_docker/prepare_uvr_assets.py",
    ".rom_docker/prepare_spleeter_assets.py",
    ".rom_docker/install_torch.py",
    "src/rhythmokie/resources/uvr_models.json",
    "src/rhythmokie/resources/spleeter_models.json",
)
APPIMAGE_TOOLS = ("appimagetool-x86_64.AppImage", "runtime-x86_64")


def _read_os_release(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values


def target_os() -> dict[str, str]:
    """Describe the OS of the builder image that packages the application."""
    release_path = Path(os.environ.get("RHYTHMOKIE_OS_RELEASE", "/etc/os-release"))
    release = _read_os_release(release_path)
    override = os.environ.get("RHYTHMOKIE_TARGET_OS", "").strip()
    if override:
        parts = override.split(None, 1)
        name = parts[0]
        version = parts[1] if len(parts) > 1 else ""
    else:
        name = release.get("ID", "").strip() or platform.system()
        version = release.get("VERSION_ID", "").strip()
        if name[:1].islower():
            name = name[:1].upper() + name[1:]
    display = f"{name} {version}".strip()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", display).strip("-") or platform.system()
    architecture = platform.machine()
    system = platform.system()
    return {
        "target_os": display,
        "os_name": name,
        "os_version": version,
        "os_slug": slug,
        "architecture": architecture,
        "platform": f"{system} {display} {architecture}".strip(),
    }


def _version_token(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._+-]+", "-", value.strip()).strip("-")


def project_version(source: Path) -> str:
    """Return the current git tag, or the nearest reachable tag, for file names."""
    git = shutil.which("git")
    if git:
        try:
            result = subprocess.run(
                [
                    git,
                    "-c",
                    "safe.directory=*",
                    "-C",
                    str(source),
                    "describe",
                    "--tags",
                    "--abbrev=0",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
        except (OSError, subprocess.SubprocessError):
            result = None
        if result is not None and result.returncode == 0:
            token = _version_token(result.stdout)
            if token:
                return token
    try:
        pyproject = (source / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        pyproject = ""
    match = re.search(r'^version\s*=\s*["\']([^"\']+)["\']', pyproject, re.MULTILINE)
    token = _version_token(match.group(1)) if match else ""
    return token or "0.0.0"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def record(source: Path, image_assets: Path) -> None:
    tools = {}
    for name in APPIMAGE_TOOLS:
        path = image_assets / "tools" / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing image build tool: {name}")
        tools[name] = {"size": path.stat().st_size, "sha256": digest(path)}
    target = image_assets / "builder.json"
    target.write_text(
        json.dumps(
            {
                "schema": 1,
                "inputs": {name: digest(source / name) for name in INPUTS},
                "tools": tools,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def verify(source: Path, image_assets: Path) -> dict:
    manifest = json.loads((image_assets / "builder.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != 1:
        raise ValueError("Unsupported builder image manifest; rebuild the Docker image.")
    expected = {name: digest(source / name) for name in INPUTS}
    recorded = manifest.get("inputs", {})
    if any(recorded.get(name) != digest for name, digest in expected.items()):
        raise ValueError("Dependencies or AI model definitions changed; rebuild the Docker image.")
    for name in APPIMAGE_TOOLS:
        path = image_assets / "tools" / name
        entry = manifest["tools"][name]
        if not path.is_file() or path.stat().st_size != entry["size"]:
            raise ValueError(f"Missing or incomplete tool in Docker image: {name}")
        if digest(path) != entry["sha256"]:
            raise ValueError(f"Damaged tool in Docker image: {name}")
    return manifest


def seed(source: Path, image_assets: Path, downloads: Path) -> None:
    manifest = verify(source, image_assets)
    downloads.mkdir(parents=True, exist_ok=True)
    for name in APPIMAGE_TOOLS:
        cached = downloads / name
        expected = manifest["tools"][name]
        if (
            cached.is_file()
            and not cached.is_symlink()
            and cached.stat().st_size == expected["size"]
            and digest(cached) == expected["sha256"]
        ):
            cached.chmod(0o755)
            print(f"Reusing verified cached artifact: {name}")
            continue
        # Restore missing/corrupt/stale cache files from the image; never download at run time.
        descriptor, temporary_name = tempfile.mkstemp(prefix=f".{name}.", dir=downloads)
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            shutil.copyfile(image_assets / "tools" / name, temporary)
            if digest(temporary) != expected["sha256"]:
                raise ValueError(f"Incomplete artifact copy: {name}")
            temporary.chmod(0o755)
            temporary.replace(cached)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Seeded build artifact from Docker image: {name}")
    (downloads / "appimage-tools.json").write_text(
        json.dumps(manifest["tools"], indent=2) + "\n", encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("record", "verify", "seed", "target-os", "version")
    )
    parser.add_argument("--slug", action="store_true", help="Print only the filename OS slug")
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--image-assets", type=Path, default=Path("/opt/rhythmokie-assets"))
    parser.add_argument("--downloads", type=Path, default=Path("/downloads"))
    args = parser.parse_args()
    try:
        if args.action == "target-os":
            info = target_os()
            print(info["os_slug"] if args.slug else json.dumps(info, indent=2) + "\n", end="")
            return 0
        if args.action == "version":
            print(project_version(args.source))
            return 0
        if args.action == "record":
            record(args.source, args.image_assets)
        elif args.action == "verify":
            verify(args.source, args.image_assets)
        else:
            seed(args.source, args.image_assets, args.downloads)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Builder image is not ready: {error}", file=sys.stderr)
        print("Rebuild using readme/01_how_to_build_docker_image.md.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
