import numpy as np
import soundfile as sf

from rhythmokie.engine.analysis import (
    MAJOR,
    MINOR,
    analyze,
    chord_templates,
    estimate_chords,
    estimate_key,
)


def test_key_profiles_and_silence():
    assert estimate_key(np.tile(MAJOR[:, None], (1, 20)))[0] == "C Major"
    assert estimate_key(np.tile(np.roll(MINOR, 9)[:, None], (1, 20)))[0] == "A Minor"
    assert estimate_key(np.zeros((12, 10))) == ("Unknown", 0.0)
    assert estimate_key(np.ones((12, 10))) == ("Unknown", 0.0)


def test_chord_timeline_merges_and_preserves_end_time():
    templates, labels = chord_templates()
    c = templates[labels.index("C")]
    am = templates[labels.index("Am")]
    chroma = np.column_stack([c] * 100 + [am] * 100 + [np.zeros(12)] * 25)
    rms = np.array([0.5] * 200 + [0.0] * 25)
    result = estimate_chords(chroma, rms, sr=100, hop=1, duration=2.25)
    assert [chord.label for chord in result] == ["C", "Am", "N"]
    assert [(chord.start, chord.end) for chord in result] == [(0, 1), (1, 2), (2, 2.25)]


def test_silent_audio_has_no_tempo_or_key(tmp_path):
    path = tmp_path / "silent.wav"
    sf.write(path, np.zeros(22050), 22050)
    result = analyze(path)
    assert result.key == "Unknown" and result.bpm is None
    assert result.chords[0].label == "N"
    assert result.to_dict()["chords"][0]["end"] == 1


def test_real_synthesized_chord_audio(tmp_path):
    sr = 22050
    time = np.arange(sr * 4) / sr
    # A C major triad: actual audio feature extraction, not mocked chroma.
    audio = sum(np.sin(2 * np.pi * frequency * time) for frequency in (261.63, 329.63, 392))
    path = tmp_path / "c-major.wav"
    sf.write(path, audio * 0.15, sr)
    result = analyze(path)
    # One isolated triad belongs to several keys; key profiles are tested separately.
    assert all(chord.label == "C" for chord in result.chords)
    assert result.chords[-1].end == 4
