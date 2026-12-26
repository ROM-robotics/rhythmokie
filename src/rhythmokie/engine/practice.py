import json
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

from rhythmokie.engine.analysis import analyze
from rhythmokie.engine.audio import decode, read_audio
from rhythmokie.engine.guitar import rhythm_guitar
from rhythmokie.engine.lyrics import empty_lyrics
from rhythmokie.engine.model_ids import (
    SPLEETER_MODEL,
    UVR_MODEL,
    UVR_VOCALS_MODEL,
    force_device,
)
from rhythmokie.engine.progress import (
    call_with_progress,
    progress_scoped,
    progress_update,
)

PRACTICE_VERSION = 3
SUPPORTED_PRACTICE_VERSIONS = (1, 2, PRACTICE_VERSION)
MODES = {
    "vocal_on_rhythm_on": (True, True),
    "vocal_off_rhythm_on": (False, True),
    "vocal_on_rhythm_off": (True, False),
    "vocal_off_rhythm_off": (False, False),
}
STEM_LENGTH_TOLERANCE_SECONDS = 0.1


def export_modes(original, vocals, rhythm, directory: Path, rate: int) -> dict[str, str]:
    if original.shape != vocals.shape or original.shape != rhythm.shape:
        raise ValueError("Stem lengths do not match the original song.")
    if not all(np.isfinite(audio).all() for audio in (original, vocals, rhythm)):
        raise ValueError("Invalid audio samples in practice stems.")

    def mix(vocal_on, rhythm_on):
        return original - (0 if vocal_on else vocals) - (0 if rhythm_on else rhythm)

    # One gain for every mode prevents volume jumps when a stem is toggled.
    peak = max(float(np.max(np.abs(mix(*mode)))) for mode in MODES.values())
    gain = min(1.0, 0.999 / peak) if peak else 1.0
    paths = {}
    for name, mode in MODES.items():
        path = directory / f"{name}.wav"
        sf.write(path, mix(*mode) * gain, rate, subtype="PCM_24")
        paths[name] = str(path)
    return paths


def _align_track(
    audio: np.ndarray,
    original: np.ndarray,
    rate: int,
    label: str,
    report: Callable[[str], None],
) -> np.ndarray:
    if audio.shape[1:] != original.shape[1:]:
        raise ValueError(f"{label} track channels do not match the source audio.")
    difference = len(audio) - len(original)
    if difference:
        tolerance = max(2048, int(rate * STEM_LENGTH_TOLERANCE_SECONDS))
        if abs(difference) > tolerance:
            raise ValueError(
                f"{label} track is {abs(difference)} samples "
                f"{'longer' if difference > 0 else 'shorter'} than the source audio."
            )
        report(
            f"Aligning {label} track to source length "
            f"({abs(difference)} sample adjustment)…"
        )
        if difference > 0:
            audio = audio[: len(original)]
        else:
            audio = np.pad(audio, ((0, -difference), (0, 0)))
    return audio


def _finish_separation_practice(
    source: Path,
    directory: Path,
    decoded: Path,
    original: np.ndarray,
    rate: int,
    vocals: np.ndarray,
    rhythm: np.ndarray,
    extracted: dict[str, Path],
    report: Callable[[str], None],
    *,
    separation: str,
    separation_mode: str,
    tracks_message: str,
) -> dict:
    progress_update(report, 0, tracks_message)
    tracks = export_modes(original, vocals, rhythm, directory, rate)
    audio_path = Path(tracks["vocal_off_rhythm_on"])
    progress_update(report, 30, "Estimating key, BPM and chord timeline…")
    analysis = analyze(audio_path).to_dict()
    progress_update(report, 90, "Saving chords, lyrics and practice files…")
    metadata = directory / "chords.json"
    metadata.write_text(json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8")
    lyrics = empty_lyrics()
    lyrics_path = directory / "lyrics.json"
    lyrics_path.write_text(json.dumps(lyrics, indent=2, ensure_ascii=False), encoding="utf-8")
    practice = {
        "version": PRACTICE_VERSION,
        "tracks": {name: Path(path).name for name, path in tracks.items()},
        "stems": {name: Path(path).name for name, path in extracted.items()},
        "lyrics": lyrics_path.name,
        "separation": separation,
        "separation_mode": separation_mode,
    }
    (directory / "practice.json").write_text(json.dumps(practice, indent=2), encoding="utf-8")
    decoded.unlink(missing_ok=True)
    progress_update(report, 100, "Practice files are ready.")
    return {
        "action": "practice",
        "title": source.stem,
        "audio": str(audio_path),
        "folder": str(directory),
        "metadata": str(metadata),
        "analysis": analysis,
        "tracks": tracks,
        "stems": {name: str(path) for name, path in extracted.items()},
        "lyrics": lyrics,
        "practice_ready": True,
        "separation_mode": separation_mode,
        "lyrics_path": str(lyrics_path),
        "lyrics_override_path": str(directory / "user_lyrics.json"),
    }


def prepare_practice(
    source: Path,
    stems: dict[str, Path],
    directory: Path,
    device: str,
    report: Callable[[str], None],
) -> dict:
    decoded = directory / "original_float.wav"
    call_with_progress(
        decode, source, decoded, report=progress_scoped(report, 0, 5)
    )
    progress_update(report, 5, "Reading decoded audio…")
    original, rate = read_audio(decoded)
    vocals, vocal_rate = read_audio(stems["vocals"])
    if rate != vocal_rate:
        raise ValueError("Vocal stem sample rate does not match the song.")
    progress_update(report, 8, "Separating rhythm guitar from lead and vocal tracks…")
    rhythm = rhythm_guitar(
        original, device, progress_scoped(report, 8, 55)
    )
    progress_update(report, 55, "Preparing Vocal / Rhythm guitar playback modes…")
    tracks = export_modes(original, vocals, rhythm, directory, rate)
    audio = Path(tracks["vocal_off_rhythm_on"])
    progress_update(report, 70, "Estimating key, BPM and chord timeline…")
    analysis = analyze(audio).to_dict()
    progress_update(report, 92, "Saving chords and lyrics…")
    (directory / "chords.json").write_text(json.dumps(analysis, indent=2), encoding="utf-8")
    lyrics = empty_lyrics()
    (directory / "lyrics.json").write_text(
        json.dumps(lyrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    practice = {
        "version": PRACTICE_VERSION,
        "tracks": {name: Path(path).name for name, path in tracks.items()},
        "lyrics": "lyrics.json",
        "rhythm_model": "HTDemucs6s + Dry Paint Dealer Undr lead/rhythm",
    }
    (directory / "practice.json").write_text(json.dumps(practice, indent=2), encoding="utf-8")
    decoded.unlink()
    progress_update(report, 100, "Practice files are ready.")
    return {
        "action": "practice",
        "title": source.stem,
        "audio": str(audio),
        "folder": str(directory),
        "metadata": str(directory / "chords.json"),
        "analysis": analysis,
        "tracks": tracks,
        "lyrics": lyrics,
        "practice_ready": True,
        "lyrics_path": str(directory / "lyrics.json"),
        "lyrics_override_path": str(directory / "user_lyrics.json"),
    }


def prepare_spleeter_practice(
    source: Path,
    directory: Path,
    device: str,
    report: Callable[[str], None],
    *,
    model: str = SPLEETER_MODEL,
) -> dict:
    """Remove vocals with the CPU-only Spleeter 2stems ONNX model."""
    from rhythmokie.engine.spleeter_separation import separate_vocals

    if model != SPLEETER_MODEL:
        raise ValueError("Unsupported Spleeter practice model.")
    selected_device = force_device(model, device)
    decoded = directory / "original_float.wav"
    call_with_progress(
        decode, source, decoded, report=progress_scoped(report, 0, 5)
    )
    progress_update(report, 5, "Reading decoded audio…")
    original, rate = read_audio(decoded)
    progress_update(report, 8, "Starting Spleeter 2stems CPU vocal removal…")
    extracted = separate_vocals(
        decoded,
        directory,
        progress_scoped(report, 8, 75),
        device=selected_device,
    )
    progress_update(report, 75, "Preparing Spleeter vocal and instrumental tracks…")
    separated = {}
    for number, name in enumerate(("vocals", "instrumental"), 1):
        if name not in extracted:
            raise RuntimeError(f"Spleeter did not produce the {name} track.")
        audio, stem_rate = read_audio(extracted[name])
        if stem_rate != rate:
            raise ValueError(
                f"Spleeter {name} track sample rate does not match the source audio."
            )
        separated[name] = _align_track(
            audio, original, rate, f"Spleeter {name}", report
        )
        progress_update(
            report,
            75 + 5 * number / 2,
            f"Prepared Spleeter {name} track.",
        )

    return _finish_separation_practice(
        source,
        directory,
        decoded,
        original,
        rate,
        separated["vocals"],
        separated["instrumental"],
        extracted,
        progress_scoped(report, 80, 100),
        separation="Spleeter 2stems (CPU)",
        separation_mode=model,
        tracks_message="Rendering Vocal / Instrumental play modes…",
    )


def prepare_uvr_practice(
    source: Path,
    directory: Path,
    device: str = "cuda",
    report: Callable[[str], None] = lambda _: None,
    *,
    model: str = UVR_MODEL,
) -> dict:
    """Separate UVR6 multi-track or vocals-only stems with matching accompaniment."""
    from rhythmokie.engine.uvr_separation import separate_instruments

    if model not in (UVR_MODEL, UVR_VOCALS_MODEL):
        raise ValueError("Unsupported UVR practice model.")
    vocals_only = model == UVR_VOCALS_MODEL
    selected_device = force_device(model, device)
    decoded = directory / "original_float.wav"
    call_with_progress(
        decode, source, decoded, report=progress_scoped(report, 0, 5)
    )
    progress_update(report, 5, "Reading decoded audio…")
    original, rate = read_audio(decoded)
    progress_update(
        report,
        8,
        "Starting UVR6 vocals-only separation on NVIDIA CUDA…"
        if vocals_only
        else "Starting UVR6 multi-track separation on NVIDIA CUDA…",
    )
    extracted = separate_instruments(
        decoded,
        directory,
        progress_scoped(report, 8, 75),
        device=selected_device,
        target_stems=("vocals",) if vocals_only else None,
    )
    progress_update(report, 75, "Preparing UVR6 separated tracks…")
    separated = {}
    total = max(1, len(extracted))
    for number, (name, path) in enumerate(extracted.items(), 1):
        audio, stem_rate = read_audio(path)
        if stem_rate != rate:
            raise ValueError(f"UVR6 {name} track sample rate does not match the source audio.")
        separated[name] = _align_track(
            audio, original, rate, f"UVR6 {name}", report
        )
        progress_update(
            report,
            75 + 7 * number / total,
            f"Prepared UVR6 {name} track.",
        )

    residual = original.copy()
    for audio in separated.values():
        residual -= audio
    remainder_name = "instrumental" if vocals_only else "other"
    residual_path = directory / f"stem_{remainder_name}.wav"
    sf.write(residual_path, residual, rate, subtype="FLOAT")
    separated[remainder_name] = residual
    extracted[remainder_name] = residual_path

    rhythm = residual if vocals_only else separated["guitar"]
    return _finish_separation_practice(
        source,
        directory,
        decoded,
        original,
        rate,
        separated["vocals"],
        rhythm,
        extracted,
        progress_scoped(report, 82, 100),
        separation="UVR6 XLANCE MSR",
        separation_mode=model,
        tracks_message=(
            "Rendering Vocal / Instrumental play modes…"
            if vocals_only
            else "Rendering Vocal / Rhythm play modes…"
        ),
    )
