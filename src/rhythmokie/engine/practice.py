import json
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

from rhythmokie.engine.analysis import analyze
from rhythmokie.engine.audio import decode, read_audio
from rhythmokie.engine.guitar import rhythm_guitar
from rhythmokie.engine.lyrics import empty_lyrics

PRACTICE_VERSION = 1
MODES = {
    "vocal_on_rhythm_on": (True, True),
    "vocal_off_rhythm_on": (False, True),
    "vocal_on_rhythm_off": (True, False),
    "vocal_off_rhythm_off": (False, False),
}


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
