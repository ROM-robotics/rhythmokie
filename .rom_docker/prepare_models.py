"""Download all runtime AI weights while building the full builder image."""

import argparse
import importlib
import json
import os
from pathlib import Path


def prepare(source: Path, models: Path) -> None:
    catalog = json.loads((source / ".rom_docker/models.json").read_text())
    models.mkdir(parents=True, exist_ok=True)
    os.environ["TORCH_HOME"] = str(models / "torch")
    os.environ["HF_HOME"] = str(models / "huggingface")
    import torch
    from demucs.pretrained import get_model
    from huggingface_hub import snapshot_download

    for name in catalog["demucs"]:
        print(f"Preparing Demucs {name}…", flush=True)
        model = get_model(name)
        del model
    module_name, function_name = catalog["guitar_role"].rsplit(".", 1)
    load_role = getattr(importlib.import_module(module_name), function_name)
    print("Preparing lead/rhythm guitar model…", flush=True)
    model = load_role(torch, Path(torch.hub.get_dir()) / "checkpoints")
    del model
    whisper = catalog["whisper"]
    print(f"Preparing {whisper['repository']} @ {whisper['revision']}…", flush=True)
    snapshot_download(
        repo_id=whisper["repository"],
        revision=whisper["revision"],
        local_dir=models / whisper["directory"],
        allow_patterns=whisper["files"],
    )
    for name in whisper["files"]:
        if not (models / whisper["directory"] / name).is_file():
            raise RuntimeError(f"Missing Whisper file: {name}")
    (models / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("/workspace"))
    parser.add_argument("--models", type=Path, default=Path("/downloads/models"))
    args = parser.parse_args()
    prepare(args.source, args.models)
