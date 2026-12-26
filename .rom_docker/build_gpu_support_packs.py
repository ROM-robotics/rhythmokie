"""Build OS-specific GPU support ZIP packs with models, CUDA wheels and manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

PACK_VERSION = "2026.12.26"
EXCLUDED_WHEEL_PREFIXES = ("triton-", "nvidia_cusolver_")
WINDOWS_README = """Rhythmokie GPU Support Pack - Windows 11
==========================================

ဒီ pack က instruction ဖိုင်ပဲပါပါတယ်။

1. Windows 11 စက်မှာ NVIDIA graphics card ရှိရပါမယ်။
2. NVIDIA official website မှ သင့် GPU နဲ့ ကိုက်ညီတဲ့ Game Ready / Studio Driver ကို download
   လုပ်ပြီး install ပါ။ Install ပြီးရင် Windows ကို restart လုပ်ပါ။
3. Command Prompt မှာ `nvidia-smi` ရိုက်ပြီး GPU နဲ့ driver အလုပ်လုပ်ကြောင်း စစ်ပါ။
4. Rhythmokie ကို ပြန်ဖွင့်ပြီး Support tab မှာ GPU Support Pack ကို download/verify လုပ်ပါ။
5. GPU နဲ့ driver အဆင်ပြေပြီဆိုရင် Model list ထဲက XLANCE MSR Multi-track သို့မဟုတ်
   XLANCE MSR Vocals-only ကို ရွေးနိုင်ပါပြီ။

Note: ZIP ထဲမှာ CUDA runtime wheels မပါပါ။ Windows build မှာ bundled runtime ကို သုံးပါတယ်။
"""


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _should_skip_member(name: str) -> bool:
    path = PurePosixPath(name)
    if ".." in path.parts or path.is_absolute():
        return True
    if path.parts[:2] == ("torch", "include"):
        return True
    if len(path.parts) >= 3 and path.parts[0] == "nvidia" and "include" in path.parts[1:3]:
        return True
    if any(part in ("tests", "test") for part in path.parts):
        # torch.testing is imported by torch at startup and must stay available.
        if not (len(path.parts) >= 2 and path.parts[:2] == ("torch", "testing")):
            return True
    return False


def _write_stream(zip_file: zipfile.ZipFile, arcname: str, source) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with zip_file.open(arcname, "w") as target:
        while True:
            block = source.read(1024 * 1024)
            if not block:
                break
            target.write(block)
            digest.update(block)
            size += len(block)
    return size, digest.hexdigest()


def _add_file(
    zip_file: zipfile.ZipFile,
    arcname: str,
    source_path: Path,
    group: str | None,
    files: list[dict],
    group_bytes: dict[str, int],
) -> None:
    with source_path.open("rb") as source:
        size, digest = _write_stream(zip_file, arcname, source)
    files.append({"path": arcname, "size": size, "sha256": digest, "group": group})
    if group:
        group_bytes[group] = group_bytes.get(group, 0) + size


def _add_wheel(
    zip_file: zipfile.ZipFile,
    wheel_path: Path,
    written: set[str],
    files: list[dict],
    group_bytes: dict[str, int],
) -> None:
    with zipfile.ZipFile(wheel_path) as wheel:
        for info in wheel.infolist():
            if info.is_dir() or _should_skip_member(info.filename):
                continue
            arcname = f"site-packages/{info.filename}"
            if arcname in written:
                continue
            written.add(arcname)
            with wheel.open(info) as source:
                size, digest = _write_stream(zip_file, arcname, source)
            files.append(
                {"path": arcname, "size": size, "sha256": digest, "group": "driver"}
            )
            group_bytes["driver"] = group_bytes.get("driver", 0) + size


def build_ubuntu_pack(
    platform_key: str,
    label: str,
    wheels_dir: Path,
    models_dir: Path,
    output_dir: Path,
) -> tuple[Path, dict]:
    filename = f"Rhythmokie-GPU-Support-{label.replace(' ', '')}.zip"
    target = output_dir / filename
    partial = target.with_suffix(".zip.part")
    output_dir.mkdir(parents=True, exist_ok=True)
    files: list[dict] = []
    group_bytes = {"models": 0, "driver": 0}
    written: set[str] = set()
    readme = (
        f"Rhythmokie GPU Support Pack - {label}\n"
        "========================================\n\n"
        "ZIP ကို Rhythmokie app Support tab ကနေ download လုပ်ပါ။\n"
        "Pack ထဲမှာ XLANCE MSR models 8 ခုနဲ့ NVIDIA CUDA runtime wheels တွေ ပါပါတယ်။\n"
        "NVIDIA graphics card နဲ့ compatible NVIDIA driver ရှိမှ GPU mode ကို သုံးနိုင်ပါတယ်။\n"
    ).encode("utf-8")
    try:
        with zipfile.ZipFile(
            partial, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True
        ) as archive:
            readme_digest = hashlib.sha256(readme).hexdigest()
            archive.writestr("README.txt", readme)
            files.append(
                {
                    "path": "README.txt",
                    "size": len(readme),
                    "sha256": readme_digest,
                    "group": None,
                }
            )
            for source in sorted(models_dir.rglob("*")):
                if not source.is_file() or source.is_symlink():
                    continue
                relative = source.relative_to(models_dir).as_posix()
                arcname = f"models/uvr/{relative}"
                _add_file(archive, arcname, source, "models", files, group_bytes)
                written.add(arcname)
            wheels = [
                path
                for path in sorted(wheels_dir.glob("*.whl"))
                if not path.name.startswith(EXCLUDED_WHEEL_PREFIXES)
            ]
            if not wheels:
                raise RuntimeError(f"No CUDA wheels found in {wheels_dir}")
            for wheel in wheels:
                _add_wheel(archive, wheel, written, files, group_bytes)
            manifest = {
                "schema": 1,
                "version": PACK_VERSION,
                "platform": platform_key,
                "label": label,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "instruction_only": False,
                "groups": {
                    "models": {"label": "Models (8 XLANCE MSR)", "bytes": group_bytes["models"]},
                    "driver": {"label": "NVIDIA CUDA Driver", "bytes": group_bytes["driver"]},
                },
                "files": files,
            }
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    sha = file_sha256(target)
    target.with_suffix(".zip.sha256").write_text(f"{sha}  {target.name}\n", encoding="utf-8")
    info = {
        "label": label,
        "filename": filename,
        "url": "",
        "sha256": sha,
        "size": target.stat().st_size,
        "instruction_only": False,
    }
    return target, info


def build_windows_pack(output_dir: Path) -> tuple[Path, dict]:
    filename = "Rhythmokie-GPU-Support-Windows11.zip"
    target = output_dir / filename
    partial = target.with_suffix(".zip.part")
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            data = WINDOWS_README.encode("utf-8")
            archive.writestr("README.txt", data)
            manifest = {
                "schema": 1,
                "version": PACK_VERSION,
                "platform": "windows11",
                "label": "Windows 11",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "instruction_only": True,
                "groups": {},
                "files": [
                    {
                        "path": "README.txt",
                        "size": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "group": None,
                    }
                ],
            }
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    sha = file_sha256(target)
    target.with_suffix(".zip.sha256").write_text(f"{sha}  {target.name}\n", encoding="utf-8")
    info = {
        "label": "Windows 11",
        "filename": filename,
        "url": "",
        "sha256": sha,
        "size": target.stat().st_size,
        "instruction_only": True,
    }
    return target, info


def update_config(path: Path, packs: dict[str, dict]) -> None:
    existing = {"schema": 1, "version": PACK_VERSION, "packs": {}}
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    existing.setdefault("packs", {})
    existing["schema"] = 1
    existing["version"] = PACK_VERSION
    for key, info in packs.items():
        previous_url = existing["packs"].get(key, {}).get("url", "")
        existing["packs"][key] = {**info, "url": previous_url}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--wheels-root", type=Path, default=project / ".rom_docker/torch-wheels"
    )
    parser.add_argument(
        "--models",
        type=Path,
        default=project / ".rom_docker/dl/gpu-support/assets/uvr",
    )
    parser.add_argument(
        "--output", type=Path, default=project / ".rom_docker/dl/gpu-support"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=project / "src/rhythmokie/resources/gpu_support.json",
    )
    parser.add_argument("--platforms", nargs="*", default=["ubuntu22", "ubuntu26", "windows11"])
    args = parser.parse_args()
    output = args.output.resolve()
    packs: dict[str, dict] = {}
    for key in args.platforms:
        if key in ("ubuntu22", "ubuntu26"):
            label = "Ubuntu 22.04" if key == "ubuntu22" else "Ubuntu 26.04"
            wheels = args.wheels_root.resolve() / key
            if not args.models.is_dir():
                raise SystemExit(f"Models dir missing: {args.models}")
            target, info = build_ubuntu_pack(key, label, wheels, args.models, output)
        elif key == "windows11":
            target, info = build_windows_pack(output)
        else:
            raise SystemExit(f"Unsupported platform: {key}")
        print(f"{key}: {target} ({info['size']} bytes) sha256={info['sha256']}")
        packs[key] = info
    if args.config:
        update_config(args.config.resolve(), packs)
        print(f"Updated {args.config}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
