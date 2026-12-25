"""Check runtime modules and the bundled, license-cleared UVR model set."""

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path


def file_digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def check(source: Path, models: Path) -> None:
    catalog = json.loads(
        (source / "src/rhythmokie/resources/uvr_models.json").read_text(encoding="utf-8")
    )
    cached = json.loads((models / "catalog.json").read_text(encoding="utf-8"))
    if cached != catalog:
        raise RuntimeError("Cached UVR models do not match the application catalog.")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    for name in (
        "numpy",
        "soundfile",
        "librosa",
        "yt_dlp",
        "torch",
        "torchaudio",
        "uvr6",
        "onnxruntime",
        "PyInstaller",
        "rhythmokie",
    ):
        importlib.import_module(name)
    import torch

    if not torch.version.cuda:
        raise RuntimeError("The builder must include CUDA-enabled PyTorch for GPU auto-detection.")
    torch.zeros(1).add_(1)

    uvr_root = models / "uvr"
    for item in catalog["models"]:
        path = uvr_root / "MDX_Net_Models" / item["file"]
        if not path.is_file() or file_digest(path) != item["sha256"]:
            raise RuntimeError(f"Missing or damaged UVR model: {item['file']}")
    for name, key in (
        ("XLANCE-MSR-LICENSE.txt", "license_sha256"),
        ("UVR6-LICENSE.txt", "uvr_license_sha256"),
        ("UVR6-THIRD-PARTY-NOTICES.md", "uvr_notices_sha256"),
    ):
        path = uvr_root / name
        if not path.is_file() or file_digest(path) != catalog[key]:
            raise RuntimeError(f"Missing or damaged model license notice: {name}")

    from uvr6.constants import MDX_ARCH_TYPE
    from uvr6.models.metadata import MetadataTables
    from uvr6.models.registry import ModelRegistry
    from uvr6.paths import AppPaths

    paths = AppPaths(
        base_dir=Path(importlib.import_module("uvr6").__file__).resolve().parent.parent,
        user_data_dir=models / ".uvr-check",
        models_dir=uvr_root,
    )
    registry = ModelRegistry(paths)
    metadata = MetadataTables(paths)
    registered = {model.path.name: model for model in registry.models(MDX_ARCH_TYPE)}
    for item in catalog["models"]:
        model = registered.get(item["file"])
        if model is None:
            raise RuntimeError(f"UVR6 did not recognize model {item['file']}")
        if not metadata.lookup(MDX_ARCH_TYPE, registry.hash_of(model.path)):
            raise RuntimeError(f"UVR6 has no settings for model {item['file']}")

    from PySide6.QtWidgets import QApplication, QWidget

    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    widget.ensurePolished()
    widget.close()
    app.processEvents()
    print("Runtime imports, Qt, UVR model files and license notices validated locally.")
    print(f"torch CUDA runtime={torch.version.cuda}; CUDA available={torch.cuda.is_available()}")
    for name in ("torch", "torchaudio", "uvr6", "onnxruntime", "PySide6"):
        print(f"{name}=={importlib.metadata.version(name)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--models", type=Path, default=Path("/opt/rhythmokie-assets/models"))
    args = parser.parse_args()
    check(args.source, args.models)
