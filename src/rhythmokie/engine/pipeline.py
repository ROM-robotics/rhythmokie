import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from typing import Callable
from uuid import uuid4

import soundfile as sf

from rhythmokie.engine.analysis import analyze
from rhythmokie.engine.audio import SAMPLE_RATE, decode, mix_stems
from rhythmokie.engine.model_ids import (
    DEFAULT_DEVICE,
    SPLEETER_MODEL,
    SPLEETER_MODELS,
    UVR_MODELS,
    force_device,
)
from rhythmokie.engine.practice import prepare_spleeter_practice, prepare_uvr_practice
from rhythmokie.engine.progress import (
    call_with_progress,
    progress_scoped,
    progress_update,
)
from rhythmokie.engine.separator import MODELS, SOURCES, separate
from rhythmokie.storage import safe_folder_name

CACHE_VERSION = "demucs-4.0.1-float-v1"
MIXES = {
    "no_vocals": ("drums", "bass", "other"),
}
ACTIONS = (*MIXES, "analyze", "practice")


def fingerprint(source: Path, model: str) -> str:
    digest = hashlib.sha256(f"{CACHE_VERSION}:{model}".encode())
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def cached_stems(directory: Path) -> dict[str, Path] | None:
    try:
        manifest = json.loads((directory / "manifest.json").read_text())
        if manifest["version"] != CACHE_VERSION:
            return None
        paths = {name: directory / f"{name}.wav" for name in SOURCES}
        for path in paths.values():
            info = sf.info(path)
            if (
                info.samplerate != SAMPLE_RATE
                or info.channels != 2
                or info.frames != manifest["frames"]
                or info.subtype != "FLOAT"
            ):
                return None
        return paths
    except (OSError, ValueError, KeyError, TypeError, sf.LibsndfileError):
        return None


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
    if model is None:
        model = SPLEETER_MODEL if action == "practice" else MODELS[0]
    if action not in ACTIONS or (
        model not in MODELS and model not in UVR_MODELS and model not in SPLEETER_MODELS
    ):
        raise ValueError("Unsupported action or model.")
    if (model in UVR_MODELS or model in SPLEETER_MODELS) and action != "practice":
        raise ValueError("AI vocal removal model jobs use the practice action.")
    device = force_device(model, device)
    cache.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    if model in UVR_MODELS or model in SPLEETER_MODELS:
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
    progress_update(report, 0, "Checking audio cache…")
    key = fingerprint(source, model)
    directory = cache / key
    stems = cached_stems(directory)
    if stems is None:
        # Temporary directories never count as a completed cache entry.
        with tempfile.TemporaryDirectory(prefix="rhythmokie-", dir=cache) as temporary:
            staging = Path(temporary)
            decoded = staging / "input.wav"
            call_with_progress(
                decode,
                source,
                decoded,
                report=progress_scoped(report, 5, 15),
            )
            separate(
                decoded,
                staging,
                model,
                device,
                progress_scoped(report, 15, 65),
            )
            progress_update(report, 65, "Validating separated stems…")
            if fingerprint(source, model) != key:
                raise RuntimeError("The source file changed during processing. Please try again.")
            frames = sf.info(staging / "vocals.wav").frames
            (staging / "manifest.json").write_text(
                json.dumps(
                    {
                        "version": CACHE_VERSION,
                        "frames": frames,
                        "model": model,
                    }
                )
            )
            decoded.unlink()
            if directory.exists():
                shutil.rmtree(directory)
            staging.rename(directory)
        progress_update(report, 70, "Cached separated stems.")
        stems = cached_stems(directory)
        if stems is None:
            raise RuntimeError("Could not validate the separated stems.")
        base_progress = 70.0
    else:
        progress_update(report, 10, "Reusing cached stems…")
        base_progress = 10.0
    base_name = safe_folder_name(source.stem, "song")[:80].rstrip(" .") or "song"
    if action == "practice":
        # Keep every asset for a song together in a folder named after it.
        job_directory = output / base_name
        if job_directory.exists():
            number = 2
            while (output / f"{base_name} ({number})").exists():
                number += 1
            job_directory = output / f"{base_name} ({number})"
    else:
        # Each completed action has its own folder; never overwrite an earlier export.
        job_directory = output / f"{base_name}-{action}-{uuid4().hex[:8]}"
    job_directory.mkdir()
    try:
        if action == "practice":
            from rhythmokie.engine.practice import prepare_practice

            return prepare_practice(
                source,
                stems,
                job_directory,
                device,
                progress_scoped(report, base_progress, 100),
            )
        if action == "analyze":
            target = job_directory / "instrumental.wav"
            span = 100.0 - base_progress
            progress_update(
                report,
                base_progress + span * 0.1,
                "Preparing instrumental for chord, key and tempo analysis…",
            )
            mix_stems(stems, MIXES["no_vocals"], target)
            progress_update(
                report,
                base_progress + span * 0.4,
                "Estimating key, BPM and chord timeline…",
            )
            analysis = analyze(target).to_dict()
            progress_update(
                report,
                base_progress + span * 0.9,
                "Saving chord, key and BPM metadata…",
            )
            metadata = job_directory / "chords.json"
            metadata.write_text(
                json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            progress_update(report, 100, "Analysis complete.")
            return {
                "action": action,
                "audio": str(target),
                "analysis": analysis,
                "metadata": str(metadata),
                "folder": str(job_directory),
            }
        span = 100.0 - base_progress
        progress_update(
            report,
            base_progress + span * 0.3,
            "Mixing and exporting 24-bit WAV…",
        )
        target = job_directory / f"{action}.wav"
        mix_stems(stems, MIXES[action], target)
        progress_update(report, 100, "Export complete.")
        return {"action": action, "audio": str(target), "folder": str(job_directory)}
    except BaseException:
        shutil.rmtree(job_directory, ignore_errors=True)
        raise
