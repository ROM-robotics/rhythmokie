"""Safe, human-readable folder names for per-song data."""

import re
from pathlib import Path

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}
MAX_FOLDER_LENGTH = 90


def safe_folder_name(title: str | None, fallback: str = "song") -> str:
    """Turn a song title into one safe folder name, preserving Unicode."""
    cleaned = _INVALID.sub("_", str(title or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = fallback
    if cleaned.split(".")[0].upper() in _RESERVED:
        cleaned = f"_{cleaned}"
    if len(cleaned) > MAX_FOLDER_LENGTH:
        cleaned = cleaned[:MAX_FOLDER_LENGTH].rstrip(" .")
    return cleaned or fallback


def unique_folder(parent: Path, title: str | None, fallback: str = "song") -> Path:
    """Return a free folder under ``parent`` named after the song title."""
    base = safe_folder_name(title, fallback)
    candidate = parent / base
    if not candidate.exists():
        return candidate
    number = 2
    while True:
        candidate = parent / f"{base} ({number})"
        if not candidate.exists():
            return candidate
        number += 1
