"""Shared PCM audio engine with simultaneous multi-device output support."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import (
    QAudioFormat,
    QAudioSink,
    QMediaDevices,
    QMediaPlayer,
)

from rhythmokie.engine.audio import SAMPLE_RATE
from rhythmokie.engine.mixer import (
    DEFAULT_BLOCK_FRAMES,
    LayerSpec,
    PcmConverter,
    StreamingMixer,
    TemporaryAudioWorkspace,
    build_test_tone_pcm,
    prepare_audio_source,
)


@dataclass(frozen=True)
class OutputDevice:
    id: str
    name: str
    is_default: bool = False


def _device_id(device) -> str:
    if device is None:
        return ""
    try:
        if device.isNull():
            return ""
    except Exception:
        pass
    try:
        raw = device.id()
    except Exception:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    try:
        return bytes(raw).decode("utf-8", errors="replace")
    except Exception:
        try:
            return str(raw.data(), "utf-8", errors="replace")
        except Exception:
            return str(raw)


def _is_no_error(error) -> bool:
    if error is None:
        return True
    try:
        if error == 0 or getattr(error, "value", None) == 0:
            return True
    except Exception:
        pass
    if getattr(error, "name", None) == "NoError":
        return True
    return str(error).endswith("NoError")


def _device_name(device) -> str:
    if device is None:
        return "Audio output"
    try:
        description = str(device.description() or "").strip()
        return description or "Audio output"
    except Exception:
        return "Audio output"


def list_output_devices() -> list[OutputDevice]:
    try:
        devices = list(QMediaDevices.audioOutputs())
    except Exception:
        devices = []
    default_id = ""
    try:
        default = QMediaDevices.defaultAudioOutput()
        if default is not None and not default.isNull():
            default_id = _device_id(default)
    except Exception:
        pass
    result = []
    seen = set()
    for device in devices:
        device_id = _device_id(device)
        if not device_id or device_id in seen:
            continue
        seen.add(device_id)
        is_default = device_id == default_id
        try:
            checker = device.isDefault
            value = checker() if callable(checker) else checker
            is_default = is_default or bool(value)
        except Exception:
            pass
        result.append(OutputDevice(id=device_id, name=_device_name(device), is_default=is_default))
    return result


def _sample_format_name(sample_format) -> str:
    formats = QAudioFormat.SampleFormat
    if sample_format == formats.Float:
        return "float32"
    if sample_format == formats.Int16:
        return "int16"
    if sample_format == formats.Int32:
        return "int32"
    if sample_format == formats.UInt8:
        return "uint8"
    return ""


def choose_output_format(device):
    """Pick a supported QAudioFormat and matching PCM converter format."""
    if device is None:
        return None
    try:
        if device.isNull():
            return None
    except Exception:
        pass
    try:
        preferred = device.preferredFormat()
    except Exception:
        preferred = None
    rates: list[int] = []
    if preferred is not None:
        try:
            preferred_rate = int(preferred.sampleRate())
            if preferred_rate > 0:
                rates.append(preferred_rate)
        except Exception:
            pass
    for rate in (SAMPLE_RATE, 48000):
        if rate not in rates:
            rates.append(rate)
    formats = QAudioFormat.SampleFormat
    for rate in rates:
        for sample_format in (formats.Float, formats.Int16, formats.Int32):
            name = _sample_format_name(sample_format)
            if not name:
                continue
            for channels in (2, 1):
                candidate = QAudioFormat()
                candidate.setSampleRate(rate)
                candidate.setChannelCount(channels)
                candidate.setSampleFormat(sample_format)
                try:
                    if device.isFormatSupported(candidate):
                        return candidate, name
                except Exception:
                    continue
    if preferred is not None:
        try:
            sample_format = preferred.sampleFormat()
            name = _sample_format_name(sample_format)
            if name:
                candidate = QAudioFormat()
                candidate.setSampleRate(int(preferred.sampleRate()) or SAMPLE_RATE)
                candidate.setChannelCount(min(2, max(1, int(preferred.channelCount()))))
                candidate.setSampleFormat(sample_format)
                return candidate, name
        except Exception:
            pass
    return None


class AudioOutputSink:
    """One open QAudioSink writing converted PCM blocks."""

    def __init__(
        self,
        device,
        qformat,
        sample_format: str,
        volume: float,
        role: str,
        parent=None,
    ):
        self.device = device
        self.device_id = _device_id(device)
        self.name = _device_name(device)
        self.qformat = qformat
        self.sample_format = sample_format
        self.role = role
        self.converter = PcmConverter(
            SAMPLE_RATE,
            int(qformat.sampleRate()),
            int(qformat.channelCount()),
            sample_format,
            volume=volume,
        )
        self.sink = QAudioSink(device, qformat, parent)
        bytes_per_frame = max(1, int(qformat.bytesPerFrame()))
        self.max_block_bytes = self.converter.max_output_frames * bytes_per_frame
        target_buffer = max(
            bytes_per_frame * int(qformat.sampleRate()) * 200 // 1000,
            self.max_block_bytes * 3,
            16384,
        )
        try:
            self.sink.setBufferSize(target_buffer)
        except Exception:
            pass
        self._io_device = None

    @property
    def running(self) -> bool:
        return self._io_device is not None

    def start(self) -> None:
        self._io_device = self.sink.start()
        if self._io_device is None:
            raise RuntimeError(f"Cannot open audio output: {self.name}")
        try:
            error = self.sink.error()
        except Exception as error:
            raise RuntimeError(f"Audio output error on {self.name}: {error}") from error
        if not _is_no_error(error):
            self.close()
            raise RuntimeError(f"Audio output error on {self.name}: {error}")

    def bytes_free(self) -> int:
        try:
            return int(self.sink.bytesFree())
        except Exception:
            return 0

    def write(self, data: bytes) -> bool:
        if not data:
            return True
        if self._io_device is None or self.bytes_free() < len(data):
            return False
        try:
            written = int(self._io_device.write(data))
        except Exception:
            return False
        return written == len(data)

    def set_volume(self, volume: float) -> None:
        self.converter.volume = max(0.0, min(1.0, float(volume)))

    def close(self) -> None:
        try:
            self.sink.stop()
        except Exception:
            pass
        self._io_device = None
        try:
            self.sink.deleteLater()
        except Exception:
            pass


class _TestTonePlayer(QObject):
    """Play one short PCM beep through a temporary QAudioSink."""

    def __init__(
        self,
        device,
        qformat,
        data: bytes,
        duration_ms: int,
        *,
        parent=None,
        on_finished=None,
    ):
        super().__init__(parent)
        self._data = bytes(data)
        self._offset = 0
        self._bytes_per_frame = max(1, int(qformat.bytesPerFrame()))
        self._finished = False
        self._on_finished = on_finished
        self.sink = QAudioSink(device, qformat, self)
        try:
            self.sink.setBufferSize(max(len(self._data), 32768))
        except Exception:
            pass
        self._io_device = self.sink.start()
        if self._io_device is None:
            raise RuntimeError(f"Cannot open audio output: {_device_name(device)}")
        try:
            error = self.sink.error()
        except Exception as error:
            raise RuntimeError(f"Audio output error on {_device_name(device)}: {error}") from error
        if not _is_no_error(error):
            raise RuntimeError(f"Audio output error on {_device_name(device)}: {error}")
        self._timer = QTimer(self)
        self._timer.setInterval(10)
        self._timer.timeout.connect(self._write_more)
        self._stop_timer = QTimer(self)
        self._stop_timer.setSingleShot(True)
        self._stop_timer.timeout.connect(self.stop_now)
        self._timer.start()
        self._stop_timer.start(max(250, int(duration_ms) + 180))
        self._write_more()

    def _write_more(self) -> None:
        if self._finished or self._io_device is None:
            return
        for _ in range(16):
            if self._offset >= len(self._data):
                return
            try:
                free = int(self.sink.bytesFree())
            except Exception:
                return
            if free < self._bytes_per_frame:
                return
            count = min(len(self._data) - self._offset, free, 8192)
            count -= count % self._bytes_per_frame
            if count <= 0:
                return
            try:
                chunk = self._data[self._offset : self._offset + count]
                written = int(self._io_device.write(chunk))
            except Exception:
                return
            if written <= 0:
                return
            self._offset += written

    def stop_now(self) -> None:
        if self._finished:
            return
        self._finished = True
        self._timer.stop()
        self._stop_timer.stop()
        try:
            self.sink.stop()
        except Exception:
            pass
        self._io_device = None
        callback = self._on_finished
        self._on_finished = None
        if callback is not None:
            callback(self)
        self.deleteLater()


class AudioEngine(QObject):
    """One streaming mixer fanned out to one or two audio output devices.

    The public playback methods mirror the subset of QMediaPlayer used by the
    desktop UI so the engine can also be used as a drop-in ``window.player``
    compatibility object in tests.
    """

    positionChanged = Signal(int)
    durationChanged = Signal(int)
    playbackStateChanged = Signal(object)
    errorOccurred = Signal(str)
    outputsChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._media_devices = QMediaDevices(self)
        self._output_devices: list[OutputDevice] = []
        self._primary_device_id = ""
        self._secondary_device_id = ""
        self._primary_volume = 1.0
        self._secondary_volume = 1.0
        self._master_volume = 0.8

        self._mixer: StreamingMixer | None = None
        self._source_url = QUrl()
        self._state = QMediaPlayer.PlaybackState.StoppedState
        self._position_ms = 0
        self._duration_ms = 0
        self._sinks: list[AudioOutputSink] = []
        self._test_tones: list[_TestTonePlayer] = []
        self._fallback = True
        self._play_base_ms = 0
        self._play_started_at = 0.0
        self._last_emit_at = 0.0
        self._emit_interval_ms = 80.0

        self._workspace = TemporaryAudioWorkspace()
        self._prepared: dict[str, tuple[tuple[int, int], Path]] = {}
        self._pump_timer = QTimer(self)
        self._pump_timer.setInterval(15)
        self._pump_timer.timeout.connect(self._pump)

        self._refresh_devices()
        try:
            self._media_devices.audioOutputsChanged.connect(self._on_devices_changed)
        except Exception:
            pass

    # ---- Device and format configuration ----

    def output_devices(self) -> list[OutputDevice]:
        return list(self._output_devices)

    def _refresh_devices(self) -> None:
        self._output_devices = list_output_devices()

    def _resolve_device(self, device_id: str):
        try:
            devices = list(QMediaDevices.audioOutputs())
        except Exception:
            devices = []
        if device_id:
            for device in devices:
                if _device_id(device) == device_id:
                    return device
        try:
            default = QMediaDevices.defaultAudioOutput()
            if default is not None and not default.isNull():
                return default
        except Exception:
            pass
        return devices[0] if devices else None

    def _desired_outputs(self) -> list[tuple[object, str, float, str]]:
        desired = []
        used: set[str] = set()
        candidates = [("primary", self._primary_device_id, self._primary_volume)]
        if self._secondary_device_id:
            candidates.append(("secondary", self._secondary_device_id, self._secondary_volume))
        for role, device_id, volume in candidates:
            device = self._resolve_device(device_id)
            if device is None:
                continue
            resolved_id = _device_id(device)
            if not resolved_id or resolved_id in used:
                continue
            used.add(resolved_id)
            desired.append((device, resolved_id, float(volume), role))
        return desired

    def set_output_config(
        self,
        primary_id: str = "",
        secondary_id: str = "",
        *,
        primary_volume: float | None = None,
        secondary_volume: float | None = None,
    ) -> None:
        self._primary_device_id = str(primary_id or "")
        self._secondary_device_id = str(secondary_id or "")
        if primary_volume is not None:
            self._primary_volume = max(0.0, min(1.0, float(primary_volume)))
        if secondary_volume is not None:
            self._secondary_volume = max(0.0, min(1.0, float(secondary_volume)))
        if not self._sinks:
            return
        desired = self._desired_outputs()
        current_ids = [sink.device_id for sink in self._sinks]
        new_ids = [item[1] for item in desired]
        if current_ids != new_ids:
            if self._state == QMediaPlayer.PlaybackState.PlayingState:
                position = self._current_position_ms()
                self._stop_outputs()
                self._position_ms = position
                if self._mixer is not None:
                    self._mixer.seek_ms(position)
                self._play_base_ms = position
                self._play_started_at = time.monotonic()
                self._start_outputs()
                self._pump_timer.start()
                self._pump()
            return
        volumes = {role: volume for _, _, volume, role in desired}
        for sink in self._sinks:
            if sink.role in volumes:
                sink.set_volume(volumes[sink.role])

    def set_master_volume(self, volume: float) -> None:
        try:
            value = float(volume)
        except (TypeError, ValueError):
            value = 0.8
        if not math.isfinite(value):
            value = 0.8
        self._master_volume = max(0.0, min(1.0, value))
        if self._mixer is not None:
            self._mixer.set_master_gain(self._master_volume)

    def set_layer_enabled(self, key: str, enabled: bool) -> None:
        if self._mixer is not None:
            self._mixer.set_layer_enabled(key, enabled)

    def set_layer_gain(self, key: str, gain: float) -> None:
        if self._mixer is not None:
            self._mixer.set_layer_gain(key, gain)

    def _test_tone_output(self, role: str) -> tuple[object | None, float]:
        if role == "secondary":
            if not self._secondary_device_id:
                return None, 0.0
            device_id = self._secondary_device_id
            volume = self._secondary_volume
        else:
            device_id = self._primary_device_id
            volume = self._primary_volume
        device = self._resolve_device(device_id)
        if device is None:
            return None, 0.0
        return device, float(volume)

    def play_test_tone(self, role: str = "primary", channel: str = "left") -> bool:
        """Play a short beep on one selected output and channel (left/right)."""
        role = "secondary" if str(role) == "secondary" else "primary"
        channel = str(channel).lower()
        if channel not in ("left", "right", "both"):
            self.errorOccurred.emit(f"Test beep failed: invalid channel {channel}.")
            return False
        self.stop_test_tones()
        label = "Output 1" if role == "primary" else "Output 2"
        device, role_volume = self._test_tone_output(role)
        if device is None:
            self.errorOccurred.emit(
                f"Test beep failed: {label} device is not selected or unavailable."
            )
            return False
        chosen = choose_output_format(device)
        if chosen is None:
            self.errorOccurred.emit(
                f"Test beep failed: no supported audio format for {_device_name(device)}."
            )
            return False
        qformat, sample_format = chosen
        level = float(self._master_volume) * float(role_volume) * 0.6
        if level <= 0.001:
            self.errorOccurred.emit(
                f"Test beep silent: {label} Volume or Master volume is 0."
            )
            return False
        if int(qformat.channelCount()) == 1 and channel in ("left", "right"):
            channel = "both"
        data = build_test_tone_pcm(
            int(qformat.sampleRate()),
            int(qformat.channelCount()),
            sample_format,
            channel=channel,
            duration_ms=320,
            level=min(0.75, level),
        )
        try:
            player = _TestTonePlayer(
                device,
                qformat,
                data,
                320,
                parent=self,
                on_finished=self._test_tone_finished,
            )
        except Exception as error:
            self.errorOccurred.emit(
                f"Test beep failed on {_device_name(device)}: {error}"
            )
            return False
        self._test_tones.append(player)
        return True

    def _test_tone_finished(self, player: _TestTonePlayer) -> None:
        if player in self._test_tones:
            self._test_tones.remove(player)

    def stop_test_tones(self) -> None:
        for player in list(self._test_tones):
            try:
                player.stop_now()
            except Exception:
                pass
        self._test_tones = []

    def _on_devices_changed(self) -> None:
        self.stop_test_tones()
        self._refresh_devices()
        self.outputsChanged.emit()
        if self._state != QMediaPlayer.PlaybackState.PlayingState:
            return
        available = {device.id for device in self._output_devices}
        if self._sinks and all(sink.device_id in available for sink in self._sinks):
            return
        position = self._current_position_ms()
        self._stop_outputs()
        self._position_ms = position
        if self._mixer is not None:
            self._mixer.seek_ms(position)
        self._play_base_ms = position
        self._play_started_at = time.monotonic()
        self._start_outputs()
        self._pump_timer.start()
        self._pump()

    # ---- Source loading ----

    def _resolve_source(self, path: Path) -> Path:
        source = Path(path).expanduser().resolve(strict=True)
        stat = source.stat()
        identity = (int(stat.st_mtime_ns), int(stat.st_size))
        key = str(source)
        cached = self._prepared.get(key)
        if cached is not None and cached[0] == identity:
            return cached[1]
        prepared = prepare_audio_source(source, self._workspace.directory)
        self._prepared[key] = (identity, prepared)
        return prepared

    def load_layers(
        self,
        specs: list[LayerSpec],
        *,
        source_url: QUrl | str | None = None,
        position_ms: int = 0,
        play: bool = False,
    ) -> None:
        self._stop_outputs()
        if self._mixer is not None:
            self._mixer.close()
            self._mixer = None
        self._duration_ms = 0
        self._position_ms = 0
        self._source_url = source_url if isinstance(source_url, QUrl) else QUrl(source_url or "")
        resolved: list[LayerSpec] = []
        for spec in specs:
            try:
                path = self._resolve_source(spec.path)
            except Exception as error:
                self.errorOccurred.emit(f"Cannot load audio for playback: {error}")
                self._set_state(QMediaPlayer.PlaybackState.StoppedState)
                return
            resolved.append(
                LayerSpec(
                    key=spec.key,
                    path=path,
                    gain=spec.gain,
                    enabled=spec.enabled,
                )
            )
        if resolved:
            try:
                self._mixer = StreamingMixer(
                    resolved,
                    sample_rate=SAMPLE_RATE,
                    master_gain=self._master_volume,
                )
            except Exception as error:
                self._mixer = None
                self.errorOccurred.emit(f"Cannot prepare audio playback: {error}")
                self._set_state(QMediaPlayer.PlaybackState.StoppedState)
                return
        if self._mixer is not None:
            clamped = max(0, min(self._mixer.duration_ms, int(position_ms)))
            self._position_ms = clamped
            self._duration_ms = self._mixer.duration_ms
            self._mixer.seek_ms(clamped)
        else:
            clamped = 0
        self.durationChanged.emit(self._duration_ms)
        self.positionChanged.emit(clamped)
        self._state = (
            QMediaPlayer.PlaybackState.PausedState
            if clamped > 0
            else QMediaPlayer.PlaybackState.StoppedState
        )
        if play and self._mixer is not None and self._duration_ms > 0:
            self.play()
        else:
            self.playbackStateChanged.emit(self._state)

    def setSource(self, url: QUrl) -> None:
        path = Path(url.toLocalFile()) if url.isLocalFile() else None
        specs = [LayerSpec("track", path)] if path is not None else []
        self.load_layers(specs, source_url=url, position_ms=0, play=False)

    def source(self) -> QUrl:
        return QUrl(self._source_url)

    # ---- Transport ----

    def _set_state(self, state) -> None:
        if self._state != state:
            self._state = state
            self.playbackStateChanged.emit(state)

    def playbackState(self):
        return self._state

    def duration(self) -> int:
        return int(self._duration_ms)

    def _current_position_ms(self) -> int:
        if self._state != QMediaPlayer.PlaybackState.PlayingState:
            return int(self._position_ms)
        elapsed = (time.monotonic() - self._play_started_at) * 1000.0
        position = self._play_base_ms + elapsed
        return int(round(max(0.0, min(float(self._duration_ms), position))))

    def position(self) -> int:
        return self._current_position_ms()

    def play(self) -> None:
        if self._mixer is None or self._duration_ms <= 0:
            return
        if self._state == QMediaPlayer.PlaybackState.PlayingState:
            return
        if self._position_ms >= self._duration_ms:
            self._position_ms = 0
            self._mixer.seek_ms(0)
            self.positionChanged.emit(0)
        self._play_base_ms = self._position_ms
        self._play_started_at = time.monotonic()
        self._last_emit_at = 0.0
        self._start_outputs()
        self._pump_timer.start()
        self._set_state(QMediaPlayer.PlaybackState.PlayingState)
        self._pump()

    def pause(self) -> None:
        if self._state != QMediaPlayer.PlaybackState.PlayingState:
            return
        position = self._current_position_ms()
        self._stop_outputs()
        self._position_ms = position
        if self._mixer is not None:
            self._mixer.seek_ms(position)
        self._state = QMediaPlayer.PlaybackState.PausedState
        self.positionChanged.emit(position)
        self.playbackStateChanged.emit(self._state)

    def stop(self) -> None:
        self._stop_outputs()
        self._position_ms = 0
        if self._mixer is not None:
            self._mixer.seek_ms(0)
        self._state = QMediaPlayer.PlaybackState.StoppedState
        self.positionChanged.emit(0)
        self.playbackStateChanged.emit(self._state)

    def setPosition(self, milliseconds: int) -> None:
        if self._mixer is None or self._duration_ms <= 0:
            return
        position = max(0, min(self._duration_ms, int(milliseconds)))
        if self._state == QMediaPlayer.PlaybackState.PlayingState:
            self._stop_outputs()
            self._position_ms = position
            self._mixer.seek_ms(position)
            self._play_base_ms = position
            self._play_started_at = time.monotonic()
            self._start_outputs()
            self._pump_timer.start()
            self._pump()
        else:
            self._position_ms = position
            self._mixer.seek_ms(position)
            if self._state == QMediaPlayer.PlaybackState.StoppedState and position > 0:
                self._state = QMediaPlayer.PlaybackState.PausedState
                self.playbackStateChanged.emit(self._state)
        self.positionChanged.emit(position)

    # ---- Output pumping ----

    def _start_outputs(self) -> None:
        self._stop_sinks()
        errors: list[str] = []
        for device, _resolved_id, volume, role in self._desired_outputs():
            chosen = choose_output_format(device)
            if chosen is None:
                errors.append(f"No supported audio format for: {_device_name(device)}")
                continue
            qformat, sample_format = chosen
            try:
                sink = AudioOutputSink(
                    device,
                    qformat,
                    sample_format,
                    volume=volume,
                    role=role,
                    parent=self,
                )
                sink.start()
                self._sinks.append(sink)
            except Exception as error:
                errors.append(str(error))
        self._fallback = not self._sinks
        if errors:
            self.errorOccurred.emit(" · ".join(errors))
        if self._fallback:
            self.errorOccurred.emit(
                "No audio output device is available; playing with a silent clock."
            )

    def _stop_sinks(self) -> None:
        sinks = self._sinks
        self._sinks = []
        for sink in sinks:
            try:
                sink.close()
            except Exception:
                pass

    def _stop_outputs(self) -> None:
        self._pump_timer.stop()
        self._stop_sinks()

    def _pump(self) -> None:
        if self._state != QMediaPlayer.PlaybackState.PlayingState:
            return
        if self._mixer is None:
            self._finish_playback()
            return
        now = time.monotonic()
        position = self._current_position_ms()
        if position >= self._duration_ms:
            self._finish_playback()
            return
        if self._sinks:
            self._pump_sinks()
        else:
            self._fallback = True
            target_frame = min(
                self._mixer.duration_frames,
                int(position * self._mixer.sample_rate / 1000.0),
            )
            while self._mixer.position_frames < target_frame:
                wanted = min(
                    DEFAULT_BLOCK_FRAMES,
                    target_frame - self._mixer.position_frames,
                )
                block = self._mixer.read_block(wanted)
                if block.shape[0] == 0:
                    break
        if now - self._last_emit_at >= self._emit_interval_ms / 1000.0:
            self._last_emit_at = now
            self.positionChanged.emit(position)

    def _pump_sinks(self) -> None:
        for _ in range(8):
            if self._mixer is None or self._mixer.exhausted:
                break
            if any(sink.bytes_free() < sink.max_block_bytes for sink in self._sinks):
                break
            block = self._mixer.read_block(DEFAULT_BLOCK_FRAMES)
            if block.shape[0] == 0:
                break
            failed = False
            for sink in self._sinks:
                data = sink.converter.convert(block)
                if data and not sink.write(data):
                    failed = True
                    break
            if failed:
                break

    def _finish_playback(self) -> None:
        self._stop_outputs()
        self._position_ms = self._duration_ms
        if self._mixer is not None:
            self._mixer.seek_ms(self._duration_ms)
        self._state = QMediaPlayer.PlaybackState.StoppedState
        self.positionChanged.emit(self._duration_ms)
        self.playbackStateChanged.emit(self._state)

    def shutdown(self) -> None:
        self.stop_test_tones()
        self._stop_outputs()
        if self._mixer is not None:
            self._mixer.close()
            self._mixer = None
        self._workspace.close()
