import sys
import types
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from rhythmokie.engine import pipeline, practice, uvr_separation
from rhythmokie.engine.audio import SAMPLE_RATE
from rhythmokie.engine.model_ids import UVR_VOCALS_MODEL


def test_uvr_runs_each_bundled_track_model_sequentially(tmp_path, song, monkeypatch):
    models = tmp_path / "uvr-models"
    models.mkdir()
    calls = []
    torch = SimpleNamespace(
        cuda=SimpleNamespace(
            is_available=lambda: True,
            get_device_name=lambda index: "Test NVIDIA GPU",
        )
    )
    monkeypatch.setitem(sys.modules, "torch", torch)

    def run(arguments):
        calls.append(arguments)
        output = tmp_path / arguments[arguments.index("--output") + 1]
        output.mkdir(parents=True, exist_ok=True)
        sf.write(
            output / "separated.wav",
            np.zeros((SAMPLE_RATE, 2), dtype=np.float32),
            SAMPLE_RATE,
        )
        return 0

    package = types.ModuleType("uvr6")
    package.__path__ = []
    cli_module = types.ModuleType("uvr6.cli")
    cli_module.main = run
    monkeypatch.setitem(sys.modules, "uvr6", package)
    monkeypatch.setitem(sys.modules, "uvr6.cli", cli_module)
    monkeypatch.setattr(uvr_separation, "models_dir", lambda: models)
    output = tmp_path / "stems"
    messages = []

    stems = uvr_separation.separate_instruments(song, output, messages.append, device="cpu")

    assert set(stems) == {
        "vocals",
        "guitar",
        "keys",
        "synthesizer",
        "bass",
        "drums",
        "percussion",
        "orchestra",
    }
    assert len(calls) == 8
    assert all(call[call.index("--method") + 1] == "mdx" for call in calls)
    assert all("--cpu" not in call for call in calls)
    assert all(path.is_file() for path in stems.values())
    assert not list(output.glob(".uvr-*"))
    assert any("8/8" in message for message in messages)
    assert any("ignoring CPU selection" in message for message in messages)


def test_model_override_accepts_immutable_verified_bundle(tmp_path, monkeypatch):
    import hashlib

    root = tmp_path / "uvr-assets"
    model_dir = root / "MDX_Net_Models"
    model_dir.mkdir(parents=True)
    weights = b"verified model fixture"
    files = {
        "XLANCE-MSR-LICENSE.txt": b"XLANCE license",
        "UVR6-LICENSE.txt": b"UVR license",
        "UVR6-THIRD-PARTY-NOTICES.md": b"UVR notices",
    }

    def digest(value):
        return hashlib.sha256(value).hexdigest()

    model = {
        "file": "xlance-test.ckpt",
        "source_file": "weights.pth",
        "size": len(weights),
        "sha256": digest(weights),
        "stem": "vocals",
        "display_name": "test model",
    }
    (model_dir / model["file"]).write_bytes(weights)
    for name, content in files.items():
        (root / name).write_bytes(content)
    catalog = {
        "repository": "test/models",
        "revision": "a" * 40,
        "license_url": "https://example.test/XLANCE-MSR-LICENSE.txt",
        "license_sha256": digest(files["XLANCE-MSR-LICENSE.txt"]),
        "uvr_repository": "test/uvr",
        "uvr_revision": "b" * 40,
        "uvr_license_sha256": digest(files["UVR6-LICENSE.txt"]),
        "uvr_notices_sha256": digest(files["UVR6-THIRD-PARTY-NOTICES.md"]),
        "models": [model],
    }
    monkeypatch.setattr(uvr_separation, "_catalog", lambda: catalog)
    monkeypatch.setenv("RHYTHMOKIE_UVR_MODELS", str(root))

    assert uvr_separation.models_dir() == root
    assert not (root / "model-catalog.json").exists()


def test_auto_device_prefers_cuda_when_available(monkeypatch):
    torch = SimpleNamespace(
        cuda=SimpleNamespace(
            is_available=lambda: True,
            get_device_name=lambda index: "Test NVIDIA GPU",
        )
    )
    monkeypatch.setitem(sys.modules, "torch", torch)
    messages = []

    assert uvr_separation._select_device("auto", messages.append) == "cuda"
    assert messages == ["Using NVIDIA CUDA GPU: Test NVIDIA GPU"]


@pytest.mark.parametrize("device", ["auto", "cpu", "cuda"])
def test_xlance_requires_available_cuda_for_every_device_choice(monkeypatch, device):
    torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
    monkeypatch.setitem(sys.modules, "torch", torch)
    messages = []

    with pytest.raises(RuntimeError, match="CUDA is unavailable"):
        uvr_separation._select_device(device, messages.append)
    if device == "cpu":
        assert messages == ["XLANCE MSR requires NVIDIA CUDA GPU; ignoring CPU selection."]
    else:
        assert messages == []


def test_xlance_without_torch_points_to_cpu_spleeter(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)
    with pytest.raises(RuntimeError, match="Use Spleeter 2stems"):
        uvr_separation._select_device("cpu", lambda _: None)


def test_xlance_forces_cpu_request_to_cuda(monkeypatch):
    torch = SimpleNamespace(
        cuda=SimpleNamespace(
            is_available=lambda: True,
            get_device_name=lambda index: "Test NVIDIA GPU",
        )
    )
    monkeypatch.setitem(sys.modules, "torch", torch)
    messages = []

    assert uvr_separation._select_device("cpu", messages.append) == "cuda"
    assert messages == [
        "XLANCE MSR requires NVIDIA CUDA GPU; ignoring CPU selection.",
        "Using NVIDIA CUDA GPU: Test NVIDIA GPU",
    ]


def test_uvr_uses_target_stems_and_residual_for_reconstructible_mix(song, tmp_path, monkeypatch):
    original, rate = sf.read(song, dtype="float32", always_2d=True)
    stems = {
        name: np.full_like(original, value)
        for name, value in (
            ("vocals", 0.01),
            ("guitar", 0.02),
            ("keys", 0.005),
            ("synthesizer", 0.003),
            ("bass", 0.004),
            ("drums", 0.006),
            ("percussion", 0.002),
            ("orchestra", 0.001),
        )
    }
    paths = {}
    for name, audio in stems.items():
        path = tmp_path / f"stem_{name}.wav"
        sf.write(path, audio, rate, subtype="FLOAT")
        paths[name] = path

    def fake_decode(source, target):
        sf.write(target, original, rate, subtype="FLOAT")

    class Analysis:
        def to_dict(self):
            return {
                "key": "C Major",
                "bpm": 120,
                "duration": 1,
                "chords": [{"start": 0, "end": 1, "label": "C", "confidence": 0.9}],
            }

    monkeypatch.setattr(practice, "decode", fake_decode)
    monkeypatch.setattr(practice, "analyze", lambda audio: Analysis())
    monkeypatch.setattr(
        uvr_separation,
        "separate_instruments",
        lambda source, output, report, device="cuda", target_stems=None: paths,
    )
    practice_directory = tmp_path / "practice"
    practice_directory.mkdir()
    result = practice.prepare_uvr_practice(song, practice_directory, "cpu", lambda _: None)
    loaded = [
        sf.read(path, dtype="float32", always_2d=True)[0] for path in result["stems"].values()
    ]
    np.testing.assert_allclose(sum(loaded), original, atol=1e-6)
    assert result["practice_ready"] and len(result["stems"]) == 9
    assert set(result["tracks"]) == set(practice.MODES)
    assert result["analysis"]["key"] == "C Major"
    assert (practice_directory / "practice.json").is_file()
    assert not (practice_directory / "original_float.wav").exists()


def test_vocals_only_mode_runs_one_model_and_saves_instrumental_residual(
    song, tmp_path, monkeypatch
):
    original, rate = sf.read(song, dtype="float32", always_2d=True)
    vocals = original[:-3] * 0.35
    vocals_path = tmp_path / "stem_vocals.wav"
    sf.write(vocals_path, vocals, rate, subtype="FLOAT")
    selected = []
    decoded_paths = []

    def fake_decode(source, target):
        decoded_paths.append(target)
        sf.write(target, original, rate, subtype="FLOAT")

    class Analysis:
        def to_dict(self):
            return {"key": "C Major", "bpm": 120, "duration": 1, "chords": []}

    def separate(source, output, report, *, device, target_stems):
        assert source == decoded_paths[0]
        assert device == "cuda"
        selected.append(target_stems)
        return {"vocals": vocals_path}

    monkeypatch.setattr(practice, "decode", fake_decode)
    monkeypatch.setattr(practice, "analyze", lambda audio: Analysis())
    monkeypatch.setattr(uvr_separation, "separate_instruments", separate)
    practice_directory = tmp_path / "vocals-only"
    practice_directory.mkdir()

    result = practice.prepare_uvr_practice(
        song,
        practice_directory,
        "cpu",
        lambda _: None,
        model=UVR_VOCALS_MODEL,
    )

    assert selected == [("vocals",)]
    assert set(result["stems"]) == {"vocals", "instrumental"}
    accompaniment, accompaniment_rate = sf.read(
        result["stems"]["instrumental"], dtype="float32", always_2d=True
    )
    assert accompaniment_rate == rate
    aligned_vocals = np.pad(vocals, ((0, 3), (0, 0)))
    np.testing.assert_allclose(accompaniment + aligned_vocals, original, atol=1e-6)
    assert result["separation_mode"] == UVR_VOCALS_MODEL
    assert set(result["tracks"]) == set(practice.MODES)


def test_pipeline_routes_uvr_model_to_uvr_practice_only(song, tmp_path, monkeypatch):
    calls = []

    def run(source, directory, device, report, *, model):
        calls.append((source, directory, device, model))
        return {"action": "practice", "folder": str(directory), "practice_ready": True}

    monkeypatch.setattr(pipeline, "prepare_uvr_practice", run)
    monkeypatch.setattr(
        pipeline,
        "separate",
        lambda *args: (_ for _ in ()).throw(AssertionError("Demucs should not run")),
    )
    result = pipeline.run(
        song,
        tmp_path / "out",
        tmp_path / "cache",
        "practice",
        model=UVR_VOCALS_MODEL,
        device="cpu",
    )
    assert result["practice_ready"] and len(calls) == 1
    assert calls[0][2] == "cuda"
    assert calls[0][3] == UVR_VOCALS_MODEL
