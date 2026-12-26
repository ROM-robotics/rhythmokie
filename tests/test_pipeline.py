import json
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf

from rhythmokie.engine.pipeline import cached_stems, fingerprint, run


def test_actions_reuse_cache_and_preserve_input(song, tmp_path, fake_separator):
    original = song.read_bytes()
    output, cache = tmp_path / "exports", tmp_path / "cache"
    folders = []
    source_samples = sf.read(song)[0]
    for action, multiplier in (("no_vocals", 6), ("no_vocals", 6), ("no_vocals", 6)):
        result = run(song, output, cache, action)
        folders.append(result["folder"])
        samples, rate = sf.read(result["audio"])
        np.testing.assert_allclose(samples, source_samples * multiplier, atol=1e-6)
        assert rate == 44100
    assert len(fake_separator) == 1
    assert len(set(folders)) == 3
    assert song.read_bytes() == original
    result = run(song, output, cache, "no_vocals")
    assert result["folder"] not in folders


def test_bad_cache_is_rebuilt(song, tmp_path, fake_separator):
    cache = tmp_path / "cache"
    run(song, tmp_path / "out", cache, "no_vocals")
    directory = cache / fingerprint(song, "htdemucs")
    (directory / "bass.wav").write_text("truncated")
    assert cached_stems(directory) is None
    run(song, tmp_path / "out", cache, "no_vocals")
    assert len(fake_separator) == 2


def test_content_and_model_change_invalidate_cache(song, tmp_path, fake_separator):
    old_key = fingerprint(song, "htdemucs")
    assert fingerprint(song, "htdemucs_ft") != old_key
    samples, rate = sf.read(song)
    sf.write(song, samples * 0.5, rate, subtype="FLOAT")
    assert fingerprint(song, "htdemucs") != old_key


def test_analysis_exports_json(song, tmp_path, fake_separator):
    result = run(song, tmp_path / "out", tmp_path / "cache", "analyze")
    with open(result["metadata"], encoding="utf-8") as stream:
        metadata = json.load(stream)
    assert metadata == result["analysis"]
    assert metadata["duration"] == 1
    assert metadata["chords"][0]["start"] == 0


def test_failure_does_not_create_valid_cache(song, tmp_path, monkeypatch):
    def fail(*args):
        raise RuntimeError("model download unavailable")

    monkeypatch.setattr("rhythmokie.engine.pipeline.separate", fail)
    cache = tmp_path / "cache"
    with pytest.raises(RuntimeError, match="download unavailable"):
        run(song, tmp_path / "out", cache, "no_vocals")
    assert not list(cache.iterdir())


def test_worker_protocol_with_cached_stems(song, tmp_path, fake_separator):
    cache, output = tmp_path / "cache", tmp_path / "out"
    run(song, output, cache, "no_vocals")
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "rhythmokie.worker",
            "--source",
            str(song),
            "--output",
            str(output),
            "--cache",
            str(cache),
            "--action",
            "no_vocals",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert process.returncode == 0, process.stderr
    events = [json.loads(line) for line in process.stdout.splitlines()]
    reuse = next(event for event in events if event.get("message") == "Reusing cached stems…")
    assert isinstance(reuse["percent"], (int, float))
    assert 0 <= reuse["percent"] <= 100
    assert any(
        event.get("event") == "progress"
        and isinstance(event.get("percent"), (int, float))
        for event in events
    )
    assert events[-1]["event"] == "result"


def test_worker_missing_input_returns_error(tmp_path):
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "rhythmokie.worker",
            "--source",
            str(tmp_path / "missing.mp3"),
            "--output",
            str(tmp_path),
            "--cache",
            str(tmp_path),
            "--action",
            "no_vocals",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert process.returncode == 1
    assert json.loads(process.stdout)["event"] == "error"


def test_worker_can_run_as_its_own_process_group_leader(tmp_path):
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "rhythmokie.worker",
            "--source",
            str(tmp_path / "missing.mp3"),
            "--output",
            str(tmp_path),
            "--cache",
            str(tmp_path),
            "--action",
            "no_vocals",
        ],
        start_new_session=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert process.returncode == 1
    assert json.loads(process.stdout)["event"] == "error"
    assert "Operation not permitted" not in process.stderr


def test_failed_export_is_removed(song, tmp_path, fake_separator, monkeypatch):
    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr("rhythmokie.engine.pipeline.mix_stems", fail)
    output, cache = tmp_path / "out", tmp_path / "cache"
    with pytest.raises(OSError, match="disk full"):
        run(song, output, cache, "no_vocals")
    assert not list(output.iterdir())
    assert cached_stems(cache / fingerprint(song, "htdemucs"))
