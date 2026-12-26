import numpy as np
import pytest
import soundfile as sf

from rhythmokie.engine.mixer import (
    LayerSpec,
    PcmConverter,
    StreamingMixer,
    StreamingResampler,
    prepare_audio_source,
)


def _write(path, data):
    sf.write(path, data.astype(np.float32), 44100, subtype="FLOAT")


def test_streaming_mixer_mixes_layers_gains_mute_and_seek(tmp_path):
    left = tmp_path / "left.wav"
    right = tmp_path / "right.wav"
    frames = 44100 // 2
    _write(left, np.column_stack((np.full(frames, 0.1), np.zeros(frames))))
    _write(right, np.column_stack((np.zeros(frames), np.full(frames, 0.25))))
    mixer = StreamingMixer(
        [
            LayerSpec("left", left, gain=0.5, enabled=True),
            LayerSpec("right", right, gain=1.0, enabled=True),
        ],
        master_gain=0.8,
    )
    try:
        assert mixer.duration_ms == 500
        block = mixer.read_block(1000)
        assert block.shape == (1000, 2)
        np.testing.assert_allclose(block[:, 0], 0.1 * 0.5 * 0.8, atol=1e-6)
        np.testing.assert_allclose(block[:, 1], 0.25 * 1.0 * 0.8, atol=1e-6)
        mixer.set_layer_enabled("left", False)
        second = mixer.read_block(100)
        np.testing.assert_allclose(second[:, 0], 0.0, atol=1e-7)
        np.testing.assert_allclose(second[:, 1], 0.2, atol=1e-6)
        mixer.seek_ms(250)
        assert mixer.position_ms == 250
        mixer.set_master_gain(0.4)
        after_seek = mixer.read_block(10)
        np.testing.assert_allclose(after_seek[:, 1], 0.1, atol=1e-6)
        remaining = mixer.read_block(100000)
        assert remaining.shape[0] == frames - int(round(0.25 * 44100)) - 10
        assert mixer.exhausted
        assert mixer.read_block(10).shape == (0, 2)
    finally:
        mixer.close()


def test_streaming_mixer_handles_short_layer_and_empty_layers(tmp_path):
    long_path = tmp_path / "long.wav"
    short_path = tmp_path / "short.wav"
    _write(long_path, np.ones((2000, 2)) * 0.1)
    _write(short_path, np.ones((500, 2)) * 0.2)
    mixer = StreamingMixer([LayerSpec("long", long_path), LayerSpec("short", short_path)])
    try:
        first = mixer.read_block(1000)
        np.testing.assert_allclose(first[:500], 0.3, atol=1e-6)
        np.testing.assert_allclose(first[500:], 0.1, atol=1e-6)
        second = mixer.read_block(1000)
        np.testing.assert_allclose(second, 0.1, atol=1e-6)
        assert mixer.exhausted
    finally:
        mixer.close()
    empty = StreamingMixer([])
    try:
        assert empty.duration_ms == 0
        assert empty.read_block(10).shape == (0, 2)
        assert empty.exhausted
    finally:
        empty.close()


def test_prepare_audio_source_reuses_ready_wav(tmp_path):
    path = tmp_path / "ready.wav"
    _write(path, np.zeros((100, 2)))
    assert prepare_audio_source(path, tmp_path / "decode") == path.resolve()


def test_streaming_resampler_is_continuous_across_blocks():
    frames = 1000
    source = np.repeat(np.arange(frames, dtype=np.float32)[:, None], 2, axis=1)
    whole = StreamingResampler(44100, 48000).process(source)
    chunked = StreamingResampler(44100, 48000)
    parts = np.concatenate((chunked.process(source[:400]), chunked.process(source[400:])))
    assert parts.shape == whole.shape
    np.testing.assert_allclose(parts, whole, atol=1e-4)
    assert 1050 <= parts.shape[0] <= 1100
    expected = np.arange(parts.shape[0], dtype=np.float32) * (44100 / 48000)
    np.testing.assert_allclose(parts[:, 0], expected, atol=0.02)
    assert StreamingResampler(44100, 44100).process(source).shape == source.shape


def test_pcm_converter_formats_channels_and_rate():
    frames = 512
    samples = np.column_stack(
        (np.linspace(-0.5, 0.5, frames), np.linspace(0.2, -0.2, frames))
    ).astype(np.float32)
    int16 = PcmConverter(44100, 44100, 2, "int16", volume=0.5)
    pcm = int16.convert(samples)
    assert len(pcm) == frames * 2 * 2
    decoded = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2) / 32767.0
    np.testing.assert_allclose(decoded, samples * 0.5, atol=2e-4)
    float32 = PcmConverter(44100, 44100, 1, "float32")
    mono = np.frombuffer(float32.convert(samples), dtype="<f4")
    assert mono.shape == (frames,)
    np.testing.assert_allclose(mono, samples.mean(axis=1), atol=1e-6)
    resampled = PcmConverter(44100, 48000, 2, "int16")
    data = resampled.convert(samples)
    assert len(data) >= int(frames * 48000 / 44100) * 4 - 8
    assert resampled.max_output_frames >= int(frames * 48000 / 44100) + 1
    with pytest.raises(ValueError):
        PcmConverter(44100, 44100, 2, "bad-format")
