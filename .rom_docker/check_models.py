"""Check installed runtime modules and load every cached AI model locally."""

import argparse
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
from unittest.mock import patch


def check(source: Path, models: Path) -> None:
    catalog = json.loads((source / ".rom_docker/models.json").read_text())
    cached = json.loads((models / "catalog.json").read_text())
    if cached != catalog:
        raise RuntimeError("Cached models do not match the image model catalog.")
    os.environ["TORCH_HOME"] = str(models / "torch")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    for name in (
        "numpy",
        "soundfile",
        "librosa",
        "yt_dlp",
        "torch",
        "torchaudio",
        "demucs",
        "faster_whisper",
        "PyInstaller",
        "rhythmokie",
    ):
        importlib.import_module(name)
    import torch
    from demucs.pretrained import get_model
    from faster_whisper import WhisperModel
    from PySide6.QtWidgets import QApplication, QWidget

    # Torch's pretrained loader otherwise attempts a download for a missing checkpoint.
    with patch("torch.hub.download_url_to_file", side_effect=RuntimeError("Missing cached model")):
        for name in catalog["demucs"]:
            model = get_model(name)
            del model
        module_name, function_name = catalog["guitar_role"].rsplit(".", 1)
        model = getattr(importlib.import_module(module_name), function_name)(
            torch, Path(torch.hub.get_dir()) / "checkpoints"
        )
        del model
    model = WhisperModel(
        str(models / catalog["whisper"]["directory"]),
        device="cpu",
        compute_type="int8",
        local_files_only=True,
    )
    del model
    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    widget.ensurePolished()
    widget.close()
    app.processEvents()
    print("Runtime imports, Qt and all cached AI models loaded locally.")
    for name in ("torch", "torchaudio", "demucs", "faster-whisper", "ctranslate2", "PySide6"):
        print(f"{name}=={importlib.metadata.version(name)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--models", type=Path, default=Path("/opt/rhythmokie-assets/models"))
    args = parser.parse_args()
    check(args.source, args.models)
