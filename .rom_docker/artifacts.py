"""Validate the preinstalled builder and reuse its AppImage tools without network access."""

import argparse
import hashlib
import json
import os
import shutil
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
    "src/rhythmokie/engine/guitar.py",
)
APPIMAGE_TOOLS = ("appimagetool-x86_64.AppImage", "runtime-x86_64")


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
    parser.add_argument("action", choices=("record", "verify", "seed"))
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--image-assets", type=Path, default=Path("/opt/rhythmokie-assets"))
    parser.add_argument("--downloads", type=Path, default=Path("/downloads"))
    args = parser.parse_args()
    try:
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
