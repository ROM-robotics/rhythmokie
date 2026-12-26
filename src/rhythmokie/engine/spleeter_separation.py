"""CPU-only Spleeter 2stems vocal removal using ONNX Runtime."""

import hashlib
import json
import os
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

import numpy as np
import soundfile as sf

from rhythmokie import __file__ as package_file
from rhythmokie.engine.audio import SAMPLE_RATE
from rhythmokie.engine.model_ids import DEVICES, SPLEETER_MODEL
from rhythmokie.engine.progress import (
    progress_percent,
    progress_scoped,
    progress_update,
)

MODEL_ID = SPLEETER_MODEL
N_FFT = 4096
HOP_LENGTH = 1024
WINDOW_LENGTH = 4096
MODEL_BINS = 1024
SPLIT_FRAMES = 512
WINDOW_COMPENSATION = 2.0 / 3.0


def _catalog() -> dict:
    path = Path(package_file).parent / "resources" / "spleeter_models.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def _user_models_dir() -> Path:
    override = os.environ.get("RHYTHMOKIE_SPLEETER_MODELS")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        return root / "Rhythmokie" / "models" / "spleeter"
    root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return root / "rhythmokie" / "models" / "spleeter"


def _select_device(device: str, report: Callable[[str], None]) -> str:
    """Spleeter 2stems always runs on CPU; GPU selection is coerced to CPU."""
    if device not in DEVICES:
        raise ValueError("Unsupported device.")
    if device != "cpu":
        report("Spleeter 2stems runs on CPU only; switching device to CPU.")
    report("Using CPU for Spleeter 2stems (low-spec mode).")
    return "cpu"


def _is_complete(model_root: Path, catalog: dict) -> bool:
    for item in catalog["models"]:
        path = model_root / item["file"]
        if not path.is_file() or path.stat().st_size != item["size"]:
            return False
        if _digest(path) != item["sha256"]:
            return False
    license_path = model_root / catalog["license_file"]
    return license_path.is_file() and _digest(license_path) == catalog["license_sha256"]


def _download(url: str, target: Path, expected: str) -> None:
    if target.is_file() and _digest(target) == expected:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    partial.unlink(missing_ok=True)
    request = Request(url, headers={"User-Agent": "Rhythmokie/Spleeter-model-cache"})
    try:
        with urlopen(request, timeout=120) as response, partial.open("wb") as stream:
            while block := response.read(1024 * 1024):
                stream.write(block)
        if _digest(partial) != expected:
            raise RuntimeError(f"Spleeter model checksum failed: {target.name}")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def models_dir() -> Path:
    """Find bundled Spleeter weights, or populate the per-user model cache."""
    catalog = _catalog()
    bundled = Path(package_file).parent / "resources" / "models" / "spleeter"
    if _is_complete(bundled, catalog):
        return bundled
    model_root = _user_models_dir()
    if _is_complete(model_root, catalog):
        return model_root
    base_url = f"https://huggingface.co/{catalog['repository']}/resolve/{catalog['revision']}/"
    for item in catalog["models"]:
        _download(base_url + item["file"], model_root / item["file"], item["sha256"])
    _download(
        catalog["license_url"],
        model_root / catalog["license_file"],
        catalog["license_sha256"],
    )
    (model_root / "model-catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return model_root


def _load_sessions(model_root: Path, catalog: dict):
    try:
        import onnxruntime as ort
    except ImportError as error:
        raise RuntimeError(
            "ONNX Runtime is required for Spleeter 2stems. "
            "Install the standard Rhythmokie dependencies and try again."
        ) from error
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(4, max(1, os.cpu_count() or 1))
    options.inter_op_num_threads = 1
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sessions = {}
    for item in catalog["models"]:
        session = ort.InferenceSession(
            str(model_root / item["file"]),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        sessions[item["stem"]] = (
            session,
            session.get_inputs()[0].name,
            session.get_outputs()[0].name,
        )
    return sessions


def _hann_window(length: int = WINDOW_LENGTH) -> np.ndarray:
    indexes = np.arange(length, dtype=np.float64)
    return (0.5 - 0.5 * np.cos(2 * np.pi * indexes / length)).astype(np.float32)


def _separate_audio(
    audio: np.ndarray,
    rate: int,
    infer: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]],
    report: Callable[[str], None],
) -> np.ndarray:
    """Run the Spleeter magnitude-mask graph and return aligned vocal samples."""
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim != 2 or audio.shape[1] != 2 or not audio.size:
        raise ValueError("Expected stereo audio for Spleeter.")
    if rate != SAMPLE_RATE:
        raise ValueError("Expected stereo 44.1 kHz audio for Spleeter.")
    if not np.isfinite(audio).all():
        raise ValueError("Invalid audio samples for Spleeter.")

    samples = audio.shape[0]
    # Spleeter's TensorFlow STFT (pad_end=True) frames from sample 0 and zero-pads
    # the end so every hop-sized frame start is covered by a complete window.
    frames_count = (samples + HOP_LENGTH - 1) // HOP_LENGTH
    padded_samples = max(samples, WINDOW_LENGTH + HOP_LENGTH * (frames_count - 1))
    padded = np.zeros((padded_samples, 2), dtype=np.float32)
    padded[:samples] = audio
    splits = (frames_count + SPLIT_FRAMES - 1) // SPLIT_FRAMES
    window = _hann_window()
    output = np.zeros((padded_samples, 2), dtype=np.float32)
    offsets = np.arange(WINDOW_LENGTH)

    for split in range(splits):
        first_frame = split * SPLIT_FRAMES
        actual = min(SPLIT_FRAMES, frames_count - first_frame)
        progress_update(
            report,
            split * 100 / splits,
            f"Spleeter 2stems · Vocal separation ({split + 1}/{splits})…",
        )
        starts = (first_frame + np.arange(actual)) * HOP_LENGTH
        frames = np.zeros((SPLIT_FRAMES, WINDOW_LENGTH, 2), dtype=np.float32)
        frames[:actual] = padded[starts[:, None] + offsets[None, :]]
        frames *= window[None, :, None]
        spectrum = np.fft.rfft(frames, n=N_FFT, axis=1).astype(np.complex64)
        magnitude = np.abs(spectrum[:, :MODEL_BINS, :]).astype(np.float32)
        inputs = np.ascontiguousarray(magnitude.transpose(2, 0, 1)[:, None, :, :])
        vocal_output, accompaniment_output = infer(inputs)
        vocal_output = np.asarray(vocal_output, dtype=np.float32)
        accompaniment_output = np.asarray(accompaniment_output, dtype=np.float32)
        if vocal_output.shape != (2, 1, SPLIT_FRAMES, MODEL_BINS) or (
            accompaniment_output.shape != vocal_output.shape
        ):
            raise RuntimeError("Spleeter returned an unexpected tensor shape.")
        vocal = vocal_output[:, 0].transpose(1, 2, 0)
        accompaniment = accompaniment_output[:, 0].transpose(1, 2, 0)
        denominator = vocal * vocal + accompaniment * accompaniment + np.float32(1e-10)
        vocal_mask = (vocal * vocal + np.float32(1e-10 / 2)) / denominator
        vocal_spectrum = np.zeros((actual, N_FFT // 2 + 1, 2), dtype=np.complex64)
        vocal_spectrum[:, :MODEL_BINS, :] = (
            spectrum[:actual, :MODEL_BINS, :] * vocal_mask[:actual]
        )
        vocal_frames = np.fft.irfft(vocal_spectrum, n=N_FFT, axis=1).astype(np.float32)
        vocal_frames *= window[None, :, None]
        for index in range(actual):
            start = (first_frame + index) * HOP_LENGTH
            end = min(start + WINDOW_LENGTH, padded_samples)
            output[start:end] += vocal_frames[index, : end - start, :]
        progress_percent(report, (split + 1) * 100 / splits)

    vocals = output[:samples] * WINDOW_COMPENSATION
    if not np.isfinite(vocals).all():
        raise RuntimeError("Spleeter returned invalid vocal samples.")
    return np.ascontiguousarray(vocals, dtype=np.float32)


def separate_vocals(
    source: Path,
    output: Path,
    report: Callable[[str], None],
    *,
    device: str = "cpu",
) -> dict[str, Path]:
    """Remove vocals on CPU and write vocal plus instrumental residual stems."""
    source = Path(source).resolve(strict=True)
    if not source.is_file():
        raise ValueError("Select an audio file.")
    progress_update(report, 0, "Preparing Spleeter 2stems on CPU…")
    _select_device(device, report)
    audio, rate = sf.read(source, dtype="float32", always_2d=True)
    if audio.shape[1] != 2:
        raise ValueError("Expected stereo 44.1 kHz audio.")
    if rate != SAMPLE_RATE:
        raise ValueError("Expected stereo 44.1 kHz audio.")
    catalog = _catalog()
    progress_update(report, 1, "Checking Spleeter 2stems model cache…")
    model_root = models_dir()
    progress_update(report, 3, "Loading Spleeter 2stems models on CPU…")
    sessions = _load_sessions(model_root, catalog)
    vocals_session, vocals_input, vocals_output = sessions["vocals"]
    accompaniment_session, accompaniment_input, accompaniment_output = sessions[
        "accompaniment"
    ]

    def infer(inputs):
        vocal = vocals_session.run([vocals_output], {vocals_input: inputs})[0]
        accompaniment = accompaniment_session.run(
            [accompaniment_output], {accompaniment_input: inputs}
        )[0]
        return vocal, accompaniment

    progress_update(report, 5, "Running Spleeter 2stems vocal separation on CPU…")
    vocals = _separate_audio(audio, rate, infer, progress_scoped(report, 5, 95))
    progress_update(report, 95, "Writing vocal and instrumental stems…")
    instrumental = np.ascontiguousarray(audio - vocals, dtype=np.float32)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    vocals_path = output / "stem_vocals.wav"
    instrumental_path = output / "stem_instrumental.wav"
    sf.write(vocals_path, vocals, rate, subtype="FLOAT")
    sf.write(instrumental_path, instrumental, rate, subtype="FLOAT")
    progress_update(report, 100, "Spleeter 2stems vocal removal finished on CPU.")
    return {"vocals": vocals_path, "instrumental": instrumental_path}
