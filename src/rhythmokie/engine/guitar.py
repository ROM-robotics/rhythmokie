"""Two-stage guitar separation: all guitars, then lead versus rhythm guitar."""

import hashlib
import inspect
from pathlib import Path
from typing import Callable

import numpy as np

from rhythmokie.engine.progress import progress_update

ROLE_REVISION = "426e5313ae90bec5840bbe9930217dee1235e36b"
ROLE_SHA256 = "946ffd50d7f2fd87e447d880525283e88bd9061e1b428d4f1d380e764d54d618"
ROLE_URL = (
    "https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/"
    f"{ROLE_REVISION}/htdemucs/demucs4_lead_rhythm_guitar_drypaint.ckpt"
)


def _role_model(torch, directory: Path):
    from demucs.htdemucs import HTDemucs

    target = directory / "lead-rhythm-guitar-drypaint.ckpt"
    directory.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        digest = hashlib.sha256()
        with target.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != ROLE_SHA256:
            raise RuntimeError(f"Guitar model is incomplete or damaged: {target}")
    else:
        torch.hub.download_url_to_file(ROLE_URL, str(target), hash_prefix=ROLE_SHA256)
    # Settings from the published HTDemucs lead/rhythm checkpoint configuration.
    settings = {
        "sources": ["lead", "rhythm"],
        "audio_channels": 2,
        "samplerate": 44100,
        "segment": 3,
        "channels": 48,
        "growth": 2,
        "nfft": 4096,
        "depth": 4,
        "rewrite": True,
        "multi_freqs": [],
        "multi_freqs_depth": 3,
        "dconv_mode": 3,
        "dconv_depth": 2,
        "dconv_comp": 8,
        "dconv_init": 1e-3,
        "t_layers": 5,
        "t_hidden_scale": 4.0,
        "t_heads": 8,
        "t_sparse_attn_window": 400,
    }
    accepted = inspect.signature(HTDemucs).parameters
    model = HTDemucs(**{name: value for name, value in settings.items() if name in accepted})
    checkpoint = torch.load(target, map_location="cpu", weights_only=True)
    state = checkpoint.get("state_dict", checkpoint)
    if state and all(name.startswith("model.") for name in state):
        state = {name.removeprefix("model."): value for name, value in state.items()}
    model.load_state_dict(state, strict=True)
    return model.eval()


def _apply(torch, model, waveform, device: str):
    from demucs.apply import apply_model

    reference = waveform.mean(0)
    mean = reference.mean()
    std = reference.std()
    if float(std) < 1e-8:
        std = waveform.std()
    if float(std) < 1e-8:
        return torch.zeros(len(model.sources), *waveform.shape)
    with torch.inference_mode():
        result = apply_model(
            model,
            ((waveform - mean) / std)[None],
            device=device,
            shifts=1,
            split=True,
            overlap=0.25,
            progress=False,
            num_workers=0,
        )[0].cpu()
    return result * std + mean / len(model.sources)


def rhythm_guitar(audio: np.ndarray, device: str, report: Callable[[str], None]) -> np.ndarray:
    import torch
    from demucs.pretrained import get_model

    selected = "cuda" if torch.cuda.is_available() else "cpu"
    if device != "auto":
        selected = device
    if selected == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable. Choose CPU or Auto.")
    torch.set_num_threads(min(8, max(1, torch.get_num_threads())))
    waveform = torch.from_numpy(audio.T.copy())
    progress_update(
        report,
        0,
        "Extracting guitar parts; the first run downloads a guitar model…",
    )
    all_guitars = get_model("htdemucs_6s").eval()
    progress_update(report, 10, "Separating all guitar parts on CPU/GPU…")
    estimates = _apply(torch, all_guitars, waveform, selected)
    guitar = estimates[all_guitars.sources.index("guitar")].clone()
    del estimates, all_guitars
    progress_update(report, 55, "Separating rhythm guitar from lead guitars…")
    role_model = _role_model(torch, Path(torch.hub.get_dir()) / "checkpoints")
    progress_update(report, 65, "Classifying rhythm and lead guitar tracks…")
    estimates = _apply(torch, role_model, guitar, selected)
    result = estimates[role_model.sources.index("rhythm")].numpy().T.copy()
    if result.shape != audio.shape or not np.isfinite(result).all():
        raise RuntimeError("Rhythm-guitar model returned invalid audio.")
    progress_update(report, 100, "Rhythm guitar ready.")
    return result
