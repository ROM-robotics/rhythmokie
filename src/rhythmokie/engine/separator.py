from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

from rhythmokie.engine.audio import SAMPLE_RATE, read_audio
from rhythmokie.engine.progress import progress_update

SOURCES = ("drums", "bass", "other", "vocals")
MODELS = ("htdemucs", "htdemucs_ft")


def separate(
    decoded: Path,
    directory: Path,
    model_name: str,
    device: str,
    report: Callable[[str], None],
) -> dict[str, Path]:
    try:
        import torch
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
    except (ImportError, OSError) as error:
        raise RuntimeError(
            "The separation engine is not installed or PyTorch cannot load. "
            "Follow the CPU/GPU setup in README.md (pip install -e '.[separation]')."
        ) from error
    if model_name not in MODELS or device not in ("auto", "cpu", "cuda"):
        raise ValueError("Unsupported model or device.")
    selected = "cuda" if torch.cuda.is_available() else "cpu"
    if device != "auto":
        selected = device
    if selected == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable. Choose Auto or CPU.")
    torch.set_num_threads(min(8, max(1, torch.get_num_threads())))
    progress_update(report, 0, "Loading Demucs model; first use downloads model weights…")
    model = get_model(model_name)
    model.eval()
    progress_update(report, 15, "Model loaded; reading decoded audio…")
    audio, rate = read_audio(decoded)
    if rate != model.samplerate or rate != SAMPLE_RATE or audio.shape[1] != 2:
        raise ValueError("Expected stereo 44.1 kHz audio.")
    waveform = torch.from_numpy(audio.T.copy())
    reference = waveform.mean(0)
    mean, std = reference.mean(), reference.std()
    if float(std) < 1e-8:
        # Opposite stereo phases can cancel in the mono reference without being silent.
        std = waveform.std()
    progress_update(
        report,
        25,
        f"Separating vocals, drums, bass and other on {selected.upper()}…",
    )
    if float(std) < 1e-8:
        separated = torch.zeros(len(model.sources), *waveform.shape)
        separated[model.sources.index("other")] = waveform
    else:
        normalized = (waveform - mean) / std
        with torch.inference_mode():
            separated = apply_model(
                model,
                normalized[None],
                device=selected,
                shifts=1,
                split=True,
                overlap=0.25,
                progress=False,
                num_workers=0,
            )[0].cpu()
        separated = separated * std + mean
    progress_update(report, 90, "Writing separated stems…")
    paths = {}
    for name, stem in zip(model.sources, separated):
        target = directory / f"{name}.wav"
        samples = stem.numpy().T
        if not np.isfinite(samples).all():
            raise RuntimeError("Model returned invalid samples. Try CPU or another model.")
        # Float stems retain their shared gain, allowing accurate later remixing.
        sf.write(target, samples, rate, subtype="FLOAT")
        paths[name] = target
    if set(paths) != set(SOURCES):
        raise RuntimeError("The selected model did not produce the required four stems.")
    progress_update(report, 100, "Demucs separation complete.")
    return paths
