from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from rhythmokie.engine.pipeline import run
from rhythmokie.engine.practice import export_modes


def test_toggles_remove_only_the_selected_role_and_preserve_both_leads(tmp_path):
    sr = 44100
    time = np.arange(sr) / sr
    lead_one = 0.05 * np.sin(2 * np.pi * 440 * time)
    lead_two = 0.04 * np.sin(2 * np.pi * 660 * time)
    rhythm = 0.06 * np.sin(2 * np.pi * 220 * time)
    vocals = 0.05 * np.sin(2 * np.pi * 330 * time)
    bass = 0.06 * np.sin(2 * np.pi * 55 * time)
    drums = np.zeros(sr)
    drums[::2205] = 0.15
    bed = lead_one + lead_two + bass + drums

    def stereo(signal):
        return np.column_stack((signal, signal)).astype("float32")

    paths = export_modes(
        stereo(bed + rhythm + vocals), stereo(vocals), stereo(rhythm), tmp_path, sr
    )
    for name, expected in (
        ("vocal_on_rhythm_on", bed + rhythm + vocals),
        ("vocal_off_rhythm_on", bed + rhythm),
        ("vocal_on_rhythm_off", bed + vocals),
        ("vocal_off_rhythm_off", bed),
    ):
        np.testing.assert_allclose(sf.read(paths[name])[0], stereo(expected), atol=1e-6)


def test_playback_modes_share_one_gain_when_clipping_is_possible(tmp_path):
    original = np.full((100, 2), 0.8, dtype=np.float32)
    vocals = np.full((100, 2), -0.6, dtype=np.float32)
    rhythm = np.full((100, 2), -0.6, dtype=np.float32)
    paths = export_modes(original, vocals, rhythm, tmp_path, 44100)
    # Both off peaks at 2.0, so every mode must use the same 0.999 / 2.0 gain.
    np.testing.assert_allclose(sf.read(paths["vocal_on_rhythm_on"])[0], 0.8 * 0.999 / 2, atol=1e-6)
    np.testing.assert_allclose(sf.read(paths["vocal_off_rhythm_off"])[0], 0.999, atol=1e-6)


def test_practice_exports_full_song_modes_and_lyrics(
    song, tmp_path, fake_separator, fake_practice_models
):
    result = run(
        song,
        tmp_path / "out",
        tmp_path / "cache",
        "practice",
        model="htdemucs",
        device="cpu",
    )
    assert len(result["tracks"]) == 4 and result["practice_ready"]
    assert result["lyrics"]["status"] == "none"
    assert result["lyrics"]["segments"] == [] and result["lyrics"]["text"] == ""
    assert Path(result["lyrics_path"]).is_file()
    assert result["analysis"]["duration"] == 1
    assert all(sf.info(path).frames == 44100 for path in result["tracks"].values())


def test_old_drum_bass_rhythm_action_is_no_longer_available(song, tmp_path):
    with pytest.raises(ValueError, match="Unsupported action"):
        run(song, tmp_path / "out", tmp_path / "cache", "no_rhythm")


def test_practice_export_uses_title_folder(
    song, tmp_path, fake_separator, fake_practice_models
):
    result = run(
        song,
        tmp_path / "out",
        tmp_path / "cache",
        "practice",
        model="htdemucs",
        device="cpu",
    )
    assert Path(result["folder"]) == tmp_path / "out" / "သီချင်း with spaces"
    assert Path(result["audio"]).parent == Path(result["folder"])
    assert Path(result["metadata"]).parent == Path(result["folder"])
    assert Path(result["lyrics_path"]).name == "lyrics.json"


def test_no_link_does_not_download_lyrics(
    song,
    tmp_path,
    fake_separator,
    fake_practice_models,
    monkeypatch,
):
    def fail(*args):
        raise AssertionError("No sheet should be downloaded without a supplied link")

    monkeypatch.setattr("rhythmokie.engine.song_links.fetch_song_sheet", fail)
    result = run(
        song,
        tmp_path / "out",
        tmp_path / "cache",
        "practice",
        model="htdemucs",
        device="cpu",
    )
    assert result["practice_ready"] and not result["lyrics"]["text"]
