import json
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

from rhythmokie.engine.analysis import analyze
from rhythmokie.engine.audio import decode, read_audio
from rhythmokie.engine.guitar import rhythm_guitar
from rhythmokie.engine.lyrics import empty_lyrics
from rhythmokie.engine.model_ids import UVR_MODEL, UVR_VOCALS_MODEL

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


def prepare_practice(
    source: Path,
    stems: dict[str, Path],
    directory: Path,
    device: str,
    report: Callable[[str], None],
) -> dict:
    decoded = directory / "original_float.wav"
    decode(source, decoded)
    original, rate = read_audio(decoded)
    vocals, vocal_rate = read_audio(stems["vocals"])
    if rate != vocal_rate:
        raise ValueError("Vocal stem sample rate does not match the song.")
    rhythm = rhythm_guitar(original, device, report)
    report("Preparing Vocal / Rhythm guitar playback modes…")
    tracks = export_modes(original, vocals, rhythm, directory, rate)
    audio = Path(tracks["vocal_off_rhythm_on"])
    report("Estimating key, BPM and chord timeline…")
    analysis = analyze(audio).to_dict()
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


def prepare_uvr_practice(
    source: Path,
    directory: Path,
    device: str,
    report: Callable[[str], None],
    *,
    model: str = UVR_MODEL,
) -> dict:
    """Separate UVR6 multi-track or vocals-only stems with matching accompaniment."""
    from rhythmokie.engine.uvr_separation import separate_instruments

    if model not in (UVR_MODEL, UVR_VOCALS_MODEL):
        raise ValueError("Unsupported UVR practice model.")
    vocals_only = model == UVR_VOCALS_MODEL
    decoded = directory / "original_float.wav"
    decode(source, decoded)
    original, rate = read_audio(decoded)
    report(
        "Starting UVR6 vocals-only separation…"
        if vocals_only
        else "Starting UVR6 multi-track separation…"
    )
    extracted = separate_instruments(
        decoded,
        directory,
        report,
        device=device,
        target_stems=("vocals",) if vocals_only else None,
    )
    separated = {}
    for name, path in extracted.items():
        audio, stem_rate = read_audio(path)
        if stem_rate != rate:
            raise ValueError(f"UVR6 {name} track sample rate does not match the source audio.")
        if audio.shape[1:] != original.shape[1:]:
            raise ValueError(f"UVR6 {name} track channels do not match the source audio.")
        difference = len(audio) - len(original)
        if difference:
            tolerance = max(2048, int(rate * STEM_LENGTH_TOLERANCE_SECONDS))
            if abs(difference) > tolerance:
                raise ValueError(
                    f"UVR6 {name} track is {abs(difference)} samples "
                    f"{'longer' if difference > 0 else 'shorter'} than the source audio."
                )
            report(
                f"Aligning UVR6 {name} track to source length "
                f"({abs(difference)} sample adjustment)…"
            )
            if difference > 0:
                audio = audio[: len(original)]
            else:
                audio = np.pad(audio, ((0, -difference), (0, 0)))
        separated[name] = audio

    residual = original.copy()
    for audio in separated.values():
        residual -= audio
    remainder_name = "instrumental" if vocals_only else "other"
    residual_path = directory / f"stem_{remainder_name}.wav"
    sf.write(residual_path, residual, rate, subtype="FLOAT")
    separated[remainder_name] = residual
    extracted[remainder_name] = residual_path

    rhythm = residual if vocals_only else separated["guitar"]
    report(
        "Rendering Vocal / Instrumental play modes…"
        if vocals_only
        else "Rendering Vocal / Rhythm play modes…"
    )
    tracks = export_modes(
        original,
        separated["vocals"],
        rhythm,
        directory,
        rate,
    )
    audio_path = Path(tracks["vocal_off_rhythm_on"])
    report("Estimating key, BPM and chord timeline…")
    analysis = analyze(audio_path).to_dict()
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
        "separation": "UVR6 XLANCE MSR",
        "separation_mode": model,
    }
    (directory / "practice.json").write_text(json.dumps(practice, indent=2), encoding="utf-8")
    decoded.unlink(missing_ok=True)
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
        "separation_mode": model,
        "lyrics_path": str(lyrics_path),
        "lyrics_override_path": str(directory / "user_lyrics.json"),
    }
