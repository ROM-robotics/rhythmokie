"""Run the supported vocal/instrument separation practice pipeline."""

import shutil
from pathlib import Path
from typing import Callable

from rhythmokie.engine.model_ids import (
    DEFAULT_DEVICE,
    DEFAULT_MODEL,
    SPLEETER_MODELS,
    UVR_MODELS,
    force_device,
)
from rhythmokie.engine.practice import prepare_spleeter_practice, prepare_uvr_practice
from rhythmokie.storage import safe_folder_name


def run(
    source: Path,
    output: Path,
    cache: Path,
    action: str,
    model: str | None = None,
    device: str = DEFAULT_DEVICE,
    report: Callable[[str], None] = lambda _: None,
) -> dict:
    source = source.resolve(strict=True)
    if not source.is_file():
        raise ValueError("Select an audio file.")
    if action != "practice":
        raise ValueError("Unsupported action or model.")
    if model is None:
        model = DEFAULT_MODEL
    if model not in SPLEETER_MODELS and model not in UVR_MODELS:
        raise ValueError("Unsupported action or model.")
    device = force_device(model, device)
    output.mkdir(parents=True, exist_ok=True)
    base_name = safe_folder_name(source.stem, "song")[:80].rstrip(" .") or "song"
    job_directory = output / base_name
    if job_directory.exists():
        number = 2
        while (output / f"{base_name} ({number})").exists():
            number += 1
        job_directory = output / f"{base_name} ({number})"
    job_directory.mkdir()
    try:
        if model in SPLEETER_MODELS:
            return prepare_spleeter_practice(
                source, job_directory, device, report, model=model
            )
        return prepare_uvr_practice(source, job_directory, device, report, model=model)
    except BaseException:
        shutil.rmtree(job_directory, ignore_errors=True)
        raise
