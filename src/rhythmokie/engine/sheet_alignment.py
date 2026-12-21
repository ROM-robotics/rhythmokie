"""Approximate an untimed chord sheet against the independently estimated AI timeline."""

import math
import re
from difflib import SequenceMatcher

import numpy as np


def chord_key(label: str) -> str:
    match = re.match(r"^([A-G])([#b♯♭]?)(.*)$", label.strip())
    if not match:
        return label
    root, accidental, quality = match.groups()
    pitch = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[root]
    pitch += 1 if accidental in ("#", "♯") else -1 if accidental in ("b", "♭") else 0
    minor = quality.startswith("m") and not quality.startswith("maj")
    return f"{pitch % 12}:{'m' if minor else 'M'}"


def sheet_timeline(analysis: dict, lyrics: dict) -> tuple[list[dict], list[dict], str]:
    duration = float(analysis.get("duration") or 0)
    ai = analysis.get("chords", [])
    if not duration and ai:
        duration = float(ai[-1]["end"])
    if not math.isfinite(duration) or duration <= 0:
        return [], [], "none"
    if lyrics.get("status") not in ("linked", "imported"):
        return [], [], "none"
    lines = lyrics.get("lines", [])
    if not lines:
        segments = []
        for segment in lyrics.get("segments", []):
            try:
                start, end = float(segment["start"]), min(float(segment["end"]), duration)
                if math.isfinite(start) and math.isfinite(end) and 0 <= start < end:
                    segments.append(dict(segment, start=start, end=end, chords=[]))
            except (KeyError, TypeError, ValueError):
                continue
        if segments:
            return sorted(segments, key=lambda row: row["start"]), [], "timestamps"
        lines = [{"text": text, "chords": []} for text in lyrics.get("text", "").splitlines()]
    if not lines:
        return [], [], "none"
    events = []
    for index, line in enumerate(lines):
        chords = line.get("chords", [])
        for chord_index, chord in enumerate(chords):
            offset = max(0, min(int(chord["offset"]), len(line["text"])))
            events.append(
                dict(
                    chord,
                    line=index,
                    offset=offset,
                    position=index
                    + (
                        offset / (len(line["text"]) + 1)
                        if line["text"]
                        else chord_index / max(1, len(chords))
                    ),
                )
            )
    events.sort(key=lambda event: event["position"])
    # Long matching chord runs provide anchors; neither these nor interpolation are vocal ASR.
    matcher = SequenceMatcher(
        None,
        [chord_key(event["label"]) for event in events],
        [chord_key(chord["label"]) for chord in ai],
        autojunk=False,
    )
    anchors = {}
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            anchors[events[block.a + offset]["position"]] = ai[block.b + offset]["start"]
    sync = lyrics.get("sync_points", [])
    if sync:
        anchors = {}
        previous_line, previous_time = -1, -1.0
        for point in sorted(sync, key=lambda point: point["line"]):
            line, seconds = point["line"], float(point["time"])
            if (
                not isinstance(line, int)
                or not 0 <= line < len(lines)
                or not math.isfinite(seconds)
                or not 0 <= seconds < duration
                or line <= previous_line
                or seconds <= previous_time
            ):
                raise ValueError("Line sync points must follow the song order and playback time.")
            anchors[float(line)] = seconds
            previous_line, previous_time = line, seconds
    anchors.setdefault(0.0, 0.0)
    anchors[float(len(lines))] = duration
    positions = sorted(anchors)
    times = [anchors[position] for position in positions]

    def at(position):
        return float(np.interp(position, positions, times))

    rows = [dict(line, start=at(index), end=at(index + 1)) for index, line in enumerate(lines)]
    for index, event in enumerate(events):
        event["start"] = at(event["position"])
        event["end"] = at(events[index + 1]["position"]) if index + 1 < len(events) else duration
    return rows, events, "manual" if sync else "estimated"


def sheet_rows(analysis: dict, lyrics: dict) -> list[dict]:
    """Compatibility view of all timed lyric lines and their overlapping AI chords."""
    rows, _, _ = sheet_timeline(analysis, dict(lyrics, status="imported"))
    if not rows:
        return [dict(chord, text="") for chord in analysis.get("chords", [])]
    duration = analysis.get("duration", rows[-1]["end"])
    intervals, cursor = [], 0.0
    for row in rows:
        if row["start"] > cursor:
            intervals.append({"start": cursor, "end": row["start"], "text": ""})
        intervals.append(dict(row))
        cursor = max(cursor, row["end"])
    if cursor < duration:
        intervals.append({"start": cursor, "end": duration, "text": ""})
    for row in intervals:
        labels = []
        for chord in analysis.get("chords", []):
            if chord["start"] < row["end"] and chord["end"] > row["start"]:
                if not labels or labels[-1] != chord["label"]:
                    labels.append(chord["label"])
        row["label"] = "  →  ".join(labels) or "N"
    return intervals
