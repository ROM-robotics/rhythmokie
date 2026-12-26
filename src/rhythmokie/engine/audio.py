import shutil
import subprocess
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

from rhythmokie.engine.progress import progress_update

SAMPLE_RATE = 44100
MAX_SECONDS = 30 * 60


def decode(
    source: Path,
    target: Path,
    report: Callable[[str], None] | None = None,
) -> None:
    """Decode the first audio stream to stereo float WAV using FFmpeg."""
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise RuntimeError("FFmpeg is missing. On Ubuntu: sudo apt install ffmpeg")
    if report is not None:
        progress_update(report, 0, "Decoding audio…")
    result = subprocess.run(
        [
            executable,
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "2",
            "-ar",
            str(SAMPLE_RATE),
            "-t",
            str(MAX_SECONDS + 1),
            "-c:a",
            "pcm_f32le",
            str(target),
        ],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"Cannot open this audio file.\n{result.stderr[-1500:]}")
    info = sf.info(target)
    if info.duration > MAX_SECONDS:
        raise ValueError("Please use a song shorter than 30 minutes.")
    if info.duration < 0.25:
        raise ValueError("The audio file must contain at least 0.25 seconds of audio.")
    if report is not None:
        progress_update(report, 100, "Audio decoded.")


def read_audio(path: Path) -> tuple[np.ndarray, int]:
    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError(f"Invalid audio samples in {path.name}")
    return audio, rate


def write_mix(path: Path, audio: np.ndarray, rate: int) -> None:
    """Apply one gain to the whole mix only when needed to avoid PCM clipping."""
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError("Cannot export empty or non-finite audio.")
    peak = float(np.max(np.abs(audio)))
    gain = min(1.0, 0.999 / peak) if peak else 1.0
    sf.write(path, audio * gain, rate, subtype="PCM_24")


def mix_stems(stems: dict[str, Path], names: tuple[str, ...], target: Path) -> None:
    mixed = None
    sample_rate = None
    for name in names:
        audio, rate = read_audio(stems[name])
        if mixed is None:
            mixed = audio
            sample_rate = rate
        else:
            if audio.shape != mixed.shape or rate != sample_rate:
                raise ValueError("Stem lengths or sample rates do not match. Clear the cache.")
            mixed += audio
    if mixed is None:
        raise ValueError("Choose at least one stem to mix.")
    write_mix(target, mixed, sample_rate)
