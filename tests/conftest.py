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
def fake_spleeter_practice(monkeypatch):
    from rhythmokie.engine import pipeline
    from rhythmokie.engine.practice import PRACTICE_VERSION, export_modes

    calls = []

    def prepare(source, directory, device, report, *, model):
        calls.append((source, device, model))
        audio, rate = sf.read(source, dtype="float32", always_2d=True)
        zeros = np.zeros_like(audio)
        tracks = export_modes(audio, zeros, zeros, directory, rate)
        duration = len(audio) / rate
        analysis = {
            "key": "C Major",
            "bpm": 120,
            "duration": duration,
            "chords": [{"start": 0, "end": duration, "label": "C", "confidence": 0.9}],
        }
        metadata = directory / "chords.json"
        metadata.write_text(json.dumps(analysis), encoding="utf-8")
        lyrics = {
            "status": "none",
            "source": "",
            "language": "",
            "segments": [],
            "text": "",
            "sync_points": [],
        }
        lyrics_path = directory / "lyrics.json"
        lyrics_path.write_text(json.dumps(lyrics), encoding="utf-8")
        practice = {
            "version": PRACTICE_VERSION,
            "tracks": {name: Path(path).name for name, path in tracks.items()},
            "stems": {},
            "lyrics": "lyrics.json",
            "separation": "Spleeter 2stems (CPU)",
            "separation_mode": model,
        }
        (directory / "practice.json").write_text(
            json.dumps(practice), encoding="utf-8"
        )
        return {
            "action": "practice",
            "title": source.stem,
            "audio": tracks["vocal_off_rhythm_on"],
            "folder": str(directory),
            "metadata": str(metadata),
            "analysis": analysis,
            "tracks": tracks,
            "stems": {},
            "lyrics": lyrics,
            "practice_ready": True,
            "separation_mode": model,
            "lyrics_path": str(lyrics_path),
            "lyrics_override_path": str(directory / "user_lyrics.json"),
        }

    monkeypatch.setattr(pipeline, "prepare_spleeter_practice", prepare)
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
