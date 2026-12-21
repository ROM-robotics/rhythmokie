import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from rhythmokie.engine.audio import decode, mix_stems, read_audio, write_mix


def test_mixing_selected_stems_keeps_shared_gain(tmp_path):
    paths = {}
    for name, value in (("vocals", 0.3), ("drums", 0.1), ("bass", -0.05), ("other", 0.2)):
        paths[name] = tmp_path / f"{name}.wav"
        sf.write(paths[name], np.full((4410, 2), value), 44100, subtype="FLOAT")
    target = tmp_path / "mix.wav"
    mix_stems(paths, ("drums", "bass", "other"), target)
    samples, rate = read_audio(target)
    np.testing.assert_allclose(samples, 0.25, atol=1e-6)
    assert rate == 44100 and sf.info(target).subtype == "PCM_24"


def test_overloaded_mix_scales_both_channels_together(tmp_path):
    target = tmp_path / "mix.wav"
    samples = np.array([[2.0, 1.0], [-2.0, -1.0]], dtype=np.float32)
    write_mix(target, samples, 44100)
    output, _ = read_audio(target)
    np.testing.assert_allclose(output, samples * (0.999 / 2), atol=1e-6)


def test_mismatched_stems_are_rejected(tmp_path):
    paths = {name: tmp_path / f"{name}.wav" for name in ("a", "b")}
    sf.write(paths["a"], np.zeros((100, 2)), 44100)
    sf.write(paths["b"], np.zeros((101, 2)), 44100)
    with pytest.raises(ValueError, match="do not match"):
        mix_stems(paths, ("a", "b"), tmp_path / "out.wav")


@pytest.mark.parametrize("samples", [np.array([[np.nan, 0]]), np.empty((0, 2))])
def test_invalid_export_samples_are_rejected(tmp_path, samples):
    with pytest.raises(ValueError):
        write_mix(tmp_path / "bad.wav", samples, 44100)


def test_decode_unicode_filename(song, tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg not installed")
    target = tmp_path / "decoded.wav"
    decode(song, target)
    info = sf.info(target)
    assert info.samplerate == 44100 and info.channels == 2 and info.frames == 44100


def test_decode_invalid_audio(tmp_path):
    source = tmp_path / "bad.mp3"
    source.write_text("not audio")
    with pytest.raises(ValueError, match="Cannot open"):
        decode(source, tmp_path / "out.wav")


def test_mp3_is_resampled_to_stereo(song, tmp_path):
    mp3 = tmp_path / "mono song.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(song),
            "-ac",
            "1",
            "-ar",
            "22050",
            str(mp3),
        ],
        check=True,
        capture_output=True,
    )
    target = tmp_path / "decoded.wav"
    decode(mp3, target)
    info = sf.info(target)
    assert info.channels == 2 and info.samplerate == 44100
    assert abs(info.duration - 1) < 0.05
