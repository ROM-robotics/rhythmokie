import json
import os
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_temporary = Path(tempfile.gettempdir())
os.environ.setdefault("NUMBA_CACHE_DIR", str(_temporary / "rhythmokie-numba"))
os.environ.setdefault("XDG_CACHE_HOME", str(_temporary / "rhythmokie-test-cache"))
os.environ.setdefault("XDG_CONFIG_HOME", str(_temporary / "rhythmokie-test-config"))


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
def fake_practice_models(monkeypatch):
    def guitar(audio, device, report):
        return audio * 0.1

    monkeypatch.setattr("rhythmokie.engine.practice.rhythm_guitar", guitar)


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
        from rhythmokie.engine.practice import MODES, PRACTICE_VERSION

        tracks = {}
        for name in MODES:
            target = directory / f"{name}.wav"
            shutil.copy2(song, target)
            tracks[name] = target.name
        (directory / "lyrics.json").write_text(
            json.dumps(
                {
                    "status": "imported",
                    "source": "test fixture",
                    "language": "en",
                    "segments": [
                        {"start": 0, "end": 0.5, "text": "First lyric line"},
                        {"start": 0.5, "end": 1, "text": "Last lyric line"},
                    ],
                    "text": "First lyric line\nLast lyric line",
                }
            )
        )
        (directory / "practice.json").write_text(
            json.dumps(
                {
                    "version": PRACTICE_VERSION,
                    "tracks": tracks,
                    "lyrics": "lyrics.json",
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
