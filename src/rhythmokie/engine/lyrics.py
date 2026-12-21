"""User-supplied TXT/LRC lyrics. Songs without a supplied sheet have no lyrics."""

import math
import re


def empty_lyrics() -> dict:
    return {
        "status": "none",
        "source": "",
        "source_url": "",
        "segments": [],
        "text": "",
    }


def parse_lyrics(text: str, duration: float) -> dict:
    """Import plain lyrics or timestamped LRC without fabricating alignment."""
    lines = []
    plain = []
    for raw in text.splitlines():
        times = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", raw)
        lyric = re.sub(r"\[[^\]]*\]", "", raw).strip()
        if not lyric:
            continue
        plain.append(lyric)
        for minutes, seconds in times:
            start = int(minutes) * 60 + float(seconds)
            if math.isfinite(start) and 0 <= start < duration:
                lines.append({"start": start, "text": lyric})
    lines.sort(key=lambda line: line["start"])
    for index, line in enumerate(lines):
        line["end"] = lines[index + 1]["start"] if index + 1 < len(lines) else duration
    return {
        "status": "imported",
        "source": "user lyrics",
        "language": None,
        "segments": lines,
        "text": "\n".join(plain),
    }
