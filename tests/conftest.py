import json
import os
import shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("NUMBA_CACHE_DIR", "/tmp/rhythmokie-numba")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/rhythmokie-test-cache")
os.environ.setdefault("XDG_CONFIG_HOME", "/tmp/rhythmokie-test-config")

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture
def song(tmp_path):
    sr = 44100
    time = np.arange(sr) / sr
    audio = 0.1 * np.sin(2 * np.pi * 220 * time)
    path = tmp_path / "သီချင်း with spaces.wav"
    sf.write(path, np.column_stack((audio, audio)), sr, subtype="FLOAT")
    return path


@pytest.fixture
def fake_separator(monkeypatch):
    from rhythmokie.engine import pipeline

    calls = []

    def separate(decoded, directory, model, device, report):
        calls.append(model)
        audio, rate = sf.read(decoded, dtype="float32", always_2d=True)
        paths = {}
        for index, name in enumerate(pipeline.SOURCES, 1):
            path = directory / f"{name}.wav"
            sf.write(path, audio * index, rate, subtype="FLOAT")
            paths[name] = path
        return paths

    monkeypatch.setattr(pipeline, "separate", separate)
    return calls


@pytest.fixture
def save_ready(song):
    def save(library, song_id, title="Test song"):
        directory = library.root / "songs" / song_id
        directory.mkdir(parents=True, exist_ok=True)
        audio = directory / "instrumental.wav"
        shutil.copy2(song, audio)
        metadata = directory / "chords.json"
        metadata.write_text(
            json.dumps(
                {
                    "key": "C Major",
                    "bpm": 120,
                    "duration": 1,
                    "chords": [
                        {"start": 0, "end": 0.5, "label": "C", "confidence": 0.9},
                        {"start": 0.5, "end": 1, "label": "Am", "confidence": 0.8},
                    ],
                }
            )
        )
        library.update(
            song_id,
            status="ready",
            title=title,
            audio=library.relative(audio),
            metadata=library.relative(metadata),
        )
        return library.ready_result(song_id)

    return save
