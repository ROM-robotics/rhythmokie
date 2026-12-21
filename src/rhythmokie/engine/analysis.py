from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


@dataclass
class Chord:
    start: float
    end: float
    label: str
    confidence: float


@dataclass
class Analysis:
    key: str
    key_confidence: float
    bpm: float | None
    duration: float
    chords: list[Chord]
    method: str = "Chroma template estimates (major/minor triads only)"

    def to_dict(self) -> dict:
        return asdict(self)


def estimate_key(chroma: np.ndarray) -> tuple[str, float]:
    mean = np.mean(chroma, axis=1)
    if np.linalg.norm(mean) < 1e-8 or np.std(mean) < 1e-8:
        return "Unknown", 0.0
    candidates = []
    for mode, profile in (("Major", MAJOR), ("Minor", MINOR)):
        for root, note in enumerate(NOTES):
            score = float(np.corrcoef(mean, np.roll(profile, root))[0, 1])
            candidates.append((score, f"{note} {mode}"))
    candidates.sort(reverse=True)
    score, key = candidates[0]
    return key, round(max(0.0, score), 3)


def chord_templates() -> tuple[np.ndarray, list[str]]:
    templates, labels = [], []
    for root, note in enumerate(NOTES):
        for suffix, intervals in (("", (0, 4, 7)), ("m", (0, 3, 7))):
            template = np.zeros(12)
            template[[(root + i) % 12 for i in intervals]] = 1 / np.sqrt(3)
            templates.append(template)
            labels.append(note + suffix)
    return np.array(templates), labels


def estimate_chords(
    chroma: np.ndarray,
    rms: np.ndarray,
    sr: int,
    hop: int,
    duration: float,
    window_seconds: float = 0.5,
) -> list[Chord]:
    templates, labels = chord_templates()
    chords: list[Chord] = []
    threshold = max(1e-5, float(np.max(rms)) * 0.025)
    for start in np.arange(0, duration, window_seconds):
        end = min(float(start + window_seconds), duration)
        first = min(int(start * sr / hop), chroma.shape[1] - 1)
        last = min(chroma.shape[1], max(first + 1, int(end * sr / hop)))
        vector = np.mean(chroma[:, first:last], axis=1)
        norm = float(np.linalg.norm(vector))
        level = float(np.mean(rms[first:last]))
        if norm < 1e-8 or level < threshold:
            label, confidence = "N", 0.0
        else:
            scores = templates @ (vector / norm)
            index = int(np.argmax(scores))
            confidence = float(scores[index])
            label = labels[index] if confidence >= 0.6 else "N"
        if chords and chords[-1].label == label:
            previous = chords[-1]
            total = end - previous.start
            previous.confidence = (
                previous.confidence * (previous.end - previous.start) + confidence * (end - start)
            ) / total
            previous.end = end
        else:
            chords.append(Chord(float(start), end, label, confidence))
    for chord in chords:
        chord.confidence = round(chord.confidence, 3)
    return chords


def analyze(path: Path) -> Analysis:
    import librosa

    sr, hop = 22050, 512
    audio, _ = librosa.load(path, sr=sr, mono=True)
    duration = len(audio) / sr
    if np.max(np.abs(audio)) < 1e-6:
        return Analysis("Unknown", 0.0, None, duration, [Chord(0, duration, "N", 0)])
    # Harmonic features reduce percussive interference. Tempo uses the full mix.
    harmonic = librosa.effects.harmonic(audio)
    chroma = librosa.feature.chroma_stft(y=harmonic, sr=sr, hop_length=hop)
    rms = librosa.feature.rms(y=harmonic, hop_length=hop)[0]
    key, confidence = estimate_key(chroma)
    tempo, beats = librosa.beat.beat_track(y=audio, sr=sr, hop_length=hop)
    bpm = float(np.asarray(tempo).reshape(-1)[0]) if len(beats) >= 2 else None
    chords = estimate_chords(chroma, rms, sr, hop, duration)
    return Analysis(key, confidence, round(bpm, 1) if bpm else None, duration, chords)
