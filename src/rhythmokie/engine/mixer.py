"""Pure-NumPy streaming PCM mixer and device-format converter.

This module has no Qt dependency so mixing, resampling and PCM conversion can be
tested independently. The Qt layer in ``rhythmokie.ui.audio_engine`` feeds the
same mixed blocks to every selected audio output device.
"""

from __future__ import annotations

import hashlib
import math
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import soundfile as sf

from rhythmokie.engine.audio import SAMPLE_RATE, decode

DEFAULT_BLOCK_FRAMES = 1024


@dataclass
class LayerSpec:
    """One mixer source layer (a prepared track or one separated stem)."""

    key: str
    path: Path
    gain: float = 1.0
    enabled: bool = True


@dataclass
class _MixerLayer:
    key: str
    path: Path
    stream: sf.SoundFile
    frames: int
    gain: float
    enabled: bool


def _is_ready_wav(path: Path) -> bool:
    try:
        info = sf.info(str(path))
        if info.samplerate != SAMPLE_RATE or info.channels != 2:
            return False
        with sf.SoundFile(str(path), "r") as stream:
            return stream.read(1, dtype="float32", always_2d=True).shape == (1, 2)
    except (OSError, RuntimeError, sf.LibsndfileError):
        return False


def prepare_audio_source(path: Path, decode_dir: Path) -> Path:
    """Return a readable 44.1 kHz stereo float WAV for any supported input."""
    source = Path(path).expanduser().resolve(strict=True)
    if _is_ready_wav(source):
        return source
    decode_dir.mkdir(parents=True, exist_ok=True)
    stat = source.stat()
    identity = f"{source}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8", "replace")
    digest = hashlib.sha256(identity).hexdigest()[:20]
    target = decode_dir / f"decoded-{digest}.wav"
    if not target.is_file():
        temporary = target.with_suffix(".wav.part")
        temporary.unlink(missing_ok=True)
        try:
            decode(source, temporary)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return target


class StreamingMixer:
    """Block-based mixer over one or more WAV/stem layers at 44.1 kHz stereo."""

    def __init__(
        self,
        specs: Iterable[LayerSpec],
        *,
        sample_rate: int = SAMPLE_RATE,
        master_gain: float = 1.0,
    ):
        self.sample_rate = int(sample_rate)
        self._lock = threading.RLock()
        self._master_gain = self._clamp_gain(master_gain)
        self._layers: list[_MixerLayer] = []
        self._layer_map: dict[str, _MixerLayer] = {}
        seen = set()
        for spec in specs:
            if not spec.key or spec.key in seen:
                raise ValueError("Mixer layer keys must be non-empty and unique.")
            seen.add(spec.key)
            path = Path(spec.path)
            stream = sf.SoundFile(str(path), "r")
            if stream.samplerate != self.sample_rate or stream.channels != 2:
                stream.close()
                raise ValueError("Mixer layers must be stereo 44.1 kHz audio.")
            layer = _MixerLayer(
                key=spec.key,
                path=path,
                stream=stream,
                frames=len(stream),
                gain=self._clamp_gain(spec.gain),
                enabled=bool(spec.enabled),
            )
            self._layers.append(layer)
            self._layer_map[spec.key] = layer
        self.duration_frames = max((layer.frames for layer in self._layers), default=0)
        self.position_frames = 0

    @staticmethod
    def _clamp_gain(value: float) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return 1.0
        if not math.isfinite(number):
            return 1.0
        return max(0.0, min(2.0, number))

    def close(self) -> None:
        with self._lock:
            for layer in self._layers:
                try:
                    layer.stream.close()
                except Exception:
                    pass
            self._layers = []
            self._layer_map = {}

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    @property
    def duration_ms(self) -> int:
        return int(round(self.duration_frames * 1000 / self.sample_rate))

    @property
    def position_ms(self) -> int:
        with self._lock:
            return int(round(self.position_frames * 1000 / self.sample_rate))

    @property
    def exhausted(self) -> bool:
        with self._lock:
            return self.position_frames >= self.duration_frames

    def seek_ms(self, milliseconds: int | float) -> None:
        with self._lock:
            try:
                value = float(milliseconds)
            except (TypeError, ValueError):
                value = 0.0
            if not math.isfinite(value):
                value = 0.0
            frame = int(round(max(0.0, value) * self.sample_rate / 1000.0))
            self.position_frames = max(0, min(self.duration_frames, frame))

    def set_master_gain(self, gain: float) -> None:
        with self._lock:
            self._master_gain = self._clamp_gain(gain)

    def set_layer_enabled(self, key: str, enabled: bool) -> None:
        with self._lock:
            layer = self._layer_map.get(key)
            if layer is not None:
                layer.enabled = bool(enabled)

    def set_layer_gain(self, key: str, gain: float) -> None:
        with self._lock:
            layer = self._layer_map.get(key)
            if layer is not None:
                layer.gain = self._clamp_gain(gain)

    def layer_keys(self) -> list[str]:
        with self._lock:
            return [layer.key for layer in self._layers]

    def read_block(self, max_frames: int = DEFAULT_BLOCK_FRAMES) -> np.ndarray:
        """Mix and advance by up to ``max_frames``; returns float32 (n, 2)."""
        with self._lock:
            if not self._layers or self.position_frames >= self.duration_frames:
                return np.empty((0, 2), dtype=np.float32)
            count = min(max(1, int(max_frames)), self.duration_frames - self.position_frames)
            mixed = np.zeros((count, 2), dtype=np.float32)
            start = self.position_frames
            for layer in self._layers:
                if not layer.enabled or layer.gain <= 0.0 or start >= layer.frames:
                    continue
                layer.stream.seek(start)
                available = min(count, layer.frames - start)
                data = layer.stream.read(
                    available, dtype="float32", always_2d=True
                ).astype(np.float32, copy=False)
                if data.shape[0] == available:
                    mixed[:available] += data * np.float32(layer.gain)
            self.position_frames += count
            if self._master_gain != 1.0:
                mixed *= np.float32(self._master_gain)
            return mixed


class StreamingResampler:
    """Sequential linear resampler safe for block-by-block streaming."""

    def __init__(self, source_rate: int, target_rate: int):
        if source_rate <= 0 or target_rate <= 0:
            raise ValueError("Sample rates must be positive.")
        self.source_rate = int(source_rate)
        self.target_rate = int(target_rate)
        self.ratio = self.source_rate / self.target_rate
        self._next_output = 0
        self._base = 0
        self._previous: np.ndarray | None = None

    def process(self, samples: np.ndarray) -> np.ndarray:
        array = np.asarray(samples, dtype=np.float32)
        if array.ndim != 2:
            raise ValueError("Expected (frames, channels) audio samples.")
        if array.shape[0] == 0:
            return array.copy()
        if self.source_rate == self.target_rate:
            self._base += array.shape[0]
            return array.copy()
        if self._previous is None:
            combined = array
            offset = self._base
        else:
            combined = np.concatenate((self._previous, array), axis=0)
            offset = self._base - 1
        end_abs = self._base + array.shape[0] - 1
        output: list[np.ndarray] = []
        while True:
            source_position = self._next_output * self.ratio
            floor = int(math.floor(source_position + 1e-12))
            if floor + 1 > end_abs:
                break
            fraction = source_position - floor
            index = floor - offset
            if index < 0 or index + 1 >= combined.shape[0]:
                break
            if fraction <= 1e-9:
                output.append(combined[index].copy())
            else:
                output.append(
                    combined[index] * np.float32(1.0 - fraction)
                    + combined[index + 1] * np.float32(fraction)
                )
            self._next_output += 1
        self._base += array.shape[0]
        self._previous = array[-1:].copy()
        if not output:
            return np.empty((0, array.shape[1]), dtype=np.float32)
        return np.asarray(output, dtype=np.float32)


class PcmConverter:
    """Convert mixed float32 stereo blocks to a QAudioSink format."""

    SAMPLE_FORMATS = ("float32", "int16", "int32", "uint8")

    def __init__(
        self,
        source_rate: int,
        output_rate: int,
        output_channels: int,
        sample_format: str,
        volume: float = 1.0,
    ):
        if sample_format not in self.SAMPLE_FORMATS:
            raise ValueError(f"Unsupported PCM sample format: {sample_format}")
        if output_channels not in (1, 2):
            raise ValueError("Only mono or stereo output devices are supported.")
        self.source_rate = int(source_rate)
        self.output_rate = int(output_rate)
        self.output_channels = int(output_channels)
        self.sample_format = sample_format
        self.volume = float(volume)
        self._resampler = (
            StreamingResampler(self.source_rate, self.output_rate)
            if self.source_rate != self.output_rate
            else None
        )

    @property
    def max_output_frames(self) -> int:
        frames = math.ceil(DEFAULT_BLOCK_FRAMES * self.output_rate / self.source_rate) + 4
        return frames

    def convert(self, samples: np.ndarray) -> bytes:
        array = np.asarray(samples, dtype=np.float32)
        if self._resampler is not None:
            array = self._resampler.process(array)
        if array.shape[0] == 0:
            return b""
        array = np.clip(array * np.float32(self.volume), -1.0, 1.0)
        if self.output_channels == 1:
            array = array.mean(axis=1, keepdims=True)
        if self.sample_format == "float32":
            return array.astype("<f4", copy=False).tobytes()
        if self.sample_format == "int16":
            return (array * 32767.0).astype("<i2").tobytes()
        if self.sample_format == "int32":
            return (array * 2147483647.0).astype("<i4").tobytes()
        return np.clip(array * 127.0 + 128.0, 0, 255).astype(np.uint8).tobytes()


def build_test_tone_pcm(
    sample_rate: int,
    channels: int,
    sample_format: str,
    *,
    channel: str = "left",
    frequency: float = 880.0,
    duration_ms: int = 320,
    level: float = 0.4,
) -> bytes:
    """Build a short faded sine beep for one output channel."""
    rate = max(1, int(sample_rate))
    channel_count = max(1, min(2, int(channels)))
    channel = str(channel).lower()
    if channel not in ("left", "right", "both"):
        raise ValueError(f"Unsupported test channel: {channel}")
    frames = max(1, int(rate * max(1, int(duration_ms)) / 1000.0))
    times = np.arange(frames, dtype=np.float32) / np.float32(rate)
    wave = np.sin(np.float32(2.0 * math.pi * float(frequency)) * times).astype(
        np.float32
    )
    fade = min(frames // 2, max(1, int(rate * 0.010)))
    if fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        wave[:fade] *= ramp
        wave[-fade:] *= ramp[::-1]
    wave *= np.float32(max(0.0, min(1.0, float(level))))
    if channel_count == 1:
        samples = wave[:, None]
    else:
        samples = np.zeros((frames, 2), dtype=np.float32)
        if channel == "right":
            samples[:, 1] = wave
        elif channel == "both":
            samples[:, 0] = wave
            samples[:, 1] = wave
        else:
            samples[:, 0] = wave
    samples = np.clip(samples, -1.0, 1.0)
    if sample_format == "float32":
        return samples.astype("<f4", copy=False).tobytes()
    if sample_format == "int16":
        return (samples * 32767.0).astype("<i2").tobytes()
    if sample_format == "int32":
        return (samples * 2147483647.0).astype("<i4").tobytes()
    if sample_format == "uint8":
        return np.clip(samples * 127.0 + 128.0, 0, 255).astype(np.uint8).tobytes()
    raise ValueError(f"Unsupported PCM sample format for beep: {sample_format}")



class TemporaryAudioWorkspace:
    """Manage decoded playback copies for non-WAV source files."""

    def __init__(self):
        self._temporary = tempfile.TemporaryDirectory(prefix="rhythmokie-play-")
        self.directory = Path(self._temporary.name)

    def close(self) -> None:
        self._temporary.cleanup()
