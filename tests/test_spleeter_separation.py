import hashlib
import json

import numpy as np
import pytest
import soundfile as sf

from rhythmokie.engine import pipeline, practice, spleeter_separation
from rhythmokie.engine.audio import SAMPLE_RATE
from rhythmokie.engine.model_ids import (
    DEFAULT_DEVICE,
    DEFAULT_MODEL,
    SPLEETER_MODEL,
    force_device,
    required_device,
)


def test_default_model_and_device_lock():
    assert DEFAULT_MODEL == SPLEETER_MODEL == "spleeter-2stems"
    assert DEFAULT_DEVICE == "cpu"
    assert required_device(SPLEETER_MODEL) == "cpu"
    assert required_device("xlance-msr") == "cuda"
    assert required_device("xlance-msr-vocals") == "cuda"
    assert force_device(SPLEETER_MODEL, "cuda") == "cpu"
    assert force_device(SPLEETER_MODEL, "auto") == "cpu"
    assert force_device("xlance-msr", "cpu") == "cuda"
    assert force_device("xlance-msr-vocals", "auto") == "cuda"


def test_spleeter_device_selection_always_uses_cpu():
    messages = []
    assert spleeter_separation._select_device("cuda", messages.append) == "cpu"
    assert any("switching device to CPU" in message for message in messages)
    assert messages[-1] == "Using CPU for Spleeter 2stems (low-spec mode)."
    with pytest.raises(ValueError, match="Unsupported device"):
        spleeter_separation._select_device("tpu", lambda _: None)


def test_spleeter_model_cache_uses_verified_override(tmp_path, monkeypatch):
    vocals = tmp_path / "vocals.onnx"
    vocals.write_bytes(b"fake vocal model")
    license_file = tmp_path / "SPLEETER-LICENSE.txt"
    license_file.write_bytes(b"MIT License")
    catalog = {
        "repository": "example/spleeter",
        "revision": "a" * 40,
        "license_url": "https://example.test/LICENSE",
        "license_file": license_file.name,
        "license_sha256": hashlib.sha256(license_file.read_bytes()).hexdigest(),
        "models": [
            {
                "stem": "vocals",
                "file": vocals.name,
                "size": vocals.stat().st_size,
                "sha256": hashlib.sha256(vocals.read_bytes()).hexdigest(),
            }
        ],
    }
    monkeypatch.setattr(spleeter_separation, "_catalog", lambda: catalog)
    monkeypatch.setenv("RHYTHMOKIE_SPLEETER_MODELS", str(tmp_path))
    assert spleeter_separation.models_dir() == tmp_path


def test_spleeter_separation_is_cpu_only_and_mix_minus_vocals_is_instrumental(
    song, tmp_path, monkeypatch
):
    model_root = tmp_path / "models"
    model_root.mkdir()

    class Session:
        def __init__(self, name):
            self.name = name

        def get_inputs(self):
            return [type("Input", (), {"name": "x"})()]

        def get_outputs(self):
            return [type("Output", (), {"name": "y"})()]

        def run(self, outputs, feeds):
            inputs = feeds["x"]
            assert inputs.shape[0] == 2 and inputs.shape[2:] == (512, 1024)
            if self.name == "vocals":
                return [inputs.copy()]
            return [np.zeros_like(inputs)]

    monkeypatch.setattr(
        spleeter_separation,
        "models_dir",
        lambda: model_root,
    )
    monkeypatch.setattr(
        spleeter_separation,
        "_load_sessions",
        lambda root, catalog: {
            "vocals": (Session("vocals"), "x", "y"),
            "accompaniment": (Session("accompaniment"), "x", "y"),
        },
    )
    messages = []
    stems = spleeter_separation.separate_vocals(
        song, tmp_path / "out", messages.append, device="cuda"
    )
    assert set(stems) == {"vocals", "instrumental"}
    assert any("switching device to CPU" in message for message in messages)
    original, rate = sf.read(song, dtype="float32", always_2d=True)
    vocals, vocal_rate = sf.read(stems["vocals"], dtype="float32", always_2d=True)
    instrumental, instrumental_rate = sf.read(
        stems["instrumental"], dtype="float32", always_2d=True
    )
    assert vocal_rate == instrumental_rate == rate == SAMPLE_RATE
    assert vocals.shape == instrumental.shape == original.shape
    assert np.isfinite(vocals).all()
    np.testing.assert_allclose(vocals + instrumental, original, atol=1e-6)


def test_spleeter_stft_uses_upstream_framing_and_crops_source_length():
    audio = np.full((20000, 2), 0.25, dtype=np.float32)
    messages = []
    vocals = spleeter_separation._separate_audio(
        audio,
        SAMPLE_RATE,
        lambda inputs: (inputs.copy(), inputs.copy()),
        messages.append,
    )
    assert vocals.shape == audio.shape
    assert np.isfinite(vocals).all()
    assert messages == ["Spleeter 2stems · Vocal separation (1/1)…"]
    # Upstream STFT frames from sample 0 with a periodic Hann window (zero at index 0).
    assert abs(float(vocals[0, 0])) < 1e-6
    np.testing.assert_allclose(vocals[8192:-8192], audio[8192:-8192] * 0.5, atol=1e-4)


def test_spleeter_reports_monotonic_numeric_percentages(song, tmp_path, monkeypatch):
    from rhythmokie.engine.progress import Progress

    events = []
    progress = Progress(lambda message, percent: events.append((message, percent)))
    model_root = tmp_path / "models"
    model_root.mkdir()

    class Session:
        def __init__(self, name):
            self.name = name

        def get_inputs(self):
            return [type("Input", (), {"name": "x"})()]

        def get_outputs(self):
            return [type("Output", (), {"name": "y"})()]

        def run(self, outputs, feeds):
            inputs = feeds["x"]
            if self.name == "vocals":
                return [inputs.copy()]
            return [np.zeros_like(inputs)]

    monkeypatch.setattr(spleeter_separation, "models_dir", lambda: model_root)
    monkeypatch.setattr(
        spleeter_separation,
        "_load_sessions",
        lambda root, catalog: {
            "vocals": (Session("vocals"), "x", "y"),
            "accompaniment": (Session("accompaniment"), "x", "y"),
        },
    )
    spleeter_separation.separate_vocals(song, tmp_path / "out", progress, device="cpu")
    percentages = [percent for _, percent in events if percent is not None]
    assert percentages
    assert percentages == sorted(percentages)
    assert percentages[0] == 0.0 and percentages[-1] == 100.0
    assert any(percent > 0 for percent in percentages)


def test_practice_spleeter_removes_vocals_and_saves_tracks(song, tmp_path, monkeypatch):
    original, rate = sf.read(song, dtype="float32", always_2d=True)
    vocals = original * 0.25
    extracted_instrumental = None

    def fake_separate(decoded, directory, report, *, device):
        nonlocal extracted_instrumental
        assert device == "cpu"
        vocals_path = directory / "stem_vocals.wav"
        instrumental_path = directory / "stem_instrumental.wav"
        sf.write(vocals_path, vocals, rate, subtype="FLOAT")
        sf.write(instrumental_path, original - vocals, rate, subtype="FLOAT")
        extracted_instrumental = instrumental_path
        return {
            "vocals": vocals_path,
            "instrumental": instrumental_path,
        }

    class Analysis:
        def to_dict(self):
            return {"key": "C Major", "bpm": 120, "duration": 1, "chords": []}

    monkeypatch.setattr(
        "rhythmokie.engine.spleeter_separation.separate_vocals", fake_separate
    )
    monkeypatch.setattr(
        practice,
        "decode",
        lambda source, target: sf.write(target, original, rate, subtype="FLOAT"),
    )
    monkeypatch.setattr(practice, "analyze", lambda audio: Analysis())
    directory = tmp_path / "spleeter"
    directory.mkdir()

    result = practice.prepare_spleeter_practice(
        song, directory, "cuda", lambda _: None, model=SPLEETER_MODEL
    )

    assert result["practice_ready"]
    assert result["separation_mode"] == SPLEETER_MODEL
    assert set(result["stems"]) == {"vocals", "instrumental"}
    assert set(result["tracks"]) == set(practice.MODES)
    assert not (directory / "original_float.wav").exists()
    saved = json.loads((directory / "practice.json").read_text(encoding="utf-8"))
    assert saved["separation_mode"] == SPLEETER_MODEL
    assert saved["separation"] == "Spleeter 2stems (CPU)"
    assert saved["stems"] == {
        "vocals": "stem_vocals.wav",
        "instrumental": "stem_instrumental.wav",
    }
    assert extracted_instrumental.is_file()
    instrumental, saved_rate = sf.read(
        result["stems"]["instrumental"], dtype="float32", always_2d=True
    )
    assert saved_rate == rate
    np.testing.assert_allclose(instrumental + vocals, original, atol=1e-6)
    karaoke, karaoke_rate = sf.read(
        result["tracks"]["vocal_off_rhythm_on"], dtype="float32", always_2d=True
    )
    assert karaoke_rate == rate
    np.testing.assert_allclose(karaoke, instrumental, atol=1e-5)


def test_pipeline_routes_spleeter_and_forces_cpu(song, tmp_path, monkeypatch):
    calls = []

    def run_spleeter(source, directory, device, report, *, model):
        calls.append((source, directory, device, model))
        return {"action": "practice", "folder": str(directory), "practice_ready": True}

    monkeypatch.setattr(pipeline, "prepare_spleeter_practice", run_spleeter)
    monkeypatch.setattr(
        pipeline,
        "prepare_uvr_practice",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("UVR should not run")),
    )
    result = pipeline.run(
        song,
        tmp_path / "out",
        tmp_path / "cache",
        "practice",
        model=SPLEETER_MODEL,
        device="cuda",
    )
    assert result["practice_ready"] and len(calls) == 1
    assert calls[0][2] == "cpu"
    assert calls[0][3] == SPLEETER_MODEL


def test_pipeline_practice_defaults_to_spleeter_cpu(song, tmp_path, monkeypatch):
    calls = []

    def run_spleeter(source, directory, device, report, *, model):
        calls.append((device, model))
        return {"action": "practice", "folder": str(directory), "practice_ready": True}

    monkeypatch.setattr(pipeline, "prepare_spleeter_practice", run_spleeter)
    result = pipeline.run(song, tmp_path / "out", tmp_path / "cache", "practice")
    assert result["practice_ready"]
    assert calls == [("cpu", SPLEETER_MODEL)]


@pytest.mark.parametrize("model", [SPLEETER_MODEL, "xlance-msr", "xlance-msr-vocals"])
def test_ai_separation_models_only_allow_practice_action(song, tmp_path, model):
    with pytest.raises(ValueError, match="Unsupported action or model"):
        pipeline.run(song, tmp_path / "out", tmp_path / "cache", "no_vocals", model=model)
    assert not (tmp_path / "out").exists()
