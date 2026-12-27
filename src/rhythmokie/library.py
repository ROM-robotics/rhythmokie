"""Durable song library and queue. Paths inside the database are relative to its root."""

import json
import math
import re
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from rhythmokie.engine.model_ids import (
    DEFAULT_DEVICE,
    DEFAULT_MODEL,
    DEVICES,
    SPLEETER_MODELS,
    UVR_MODELS,
    force_device,
)

ACTIVE_STATUSES = ("processing", "downloading", "separating", "analyzing", "transcribing")
STATUSES = (*ACTIVE_STATUSES, "queued", "ready", "failed", "cancelled")


def youtube_url(value: str) -> tuple[str, str]:
    """Accept individual YouTube videos and strip playlist/tracking parameters."""
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or parts.username or parts.password:
        raise ValueError("Use a YouTube video link.")
    if parts.port not in (None, 80, 443):
        raise ValueError("Use a standard YouTube video link.")
    segments = parts.path.strip("/").split("/")
    video_id = ""
    if host in ("youtu.be", "www.youtu.be") and len(segments) == 1:
        video_id = segments[0]
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if parts.path.rstrip("/") == "/watch":
            video_id = parse_qs(parts.query).get("v", [""])[0]
        elif len(segments) == 2 and segments[0] in ("shorts", "live", "embed"):
            video_id = segments[1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Use an individual YouTube video link, one per line.")
    return video_id, f"https://www.youtube.com/watch?v={video_id}"


class Library:
    def __init__(self, root: Path):
        self.root = root.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.database = self.root / "library.sqlite3"
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS songs (
                    position INTEGER PRIMARY KEY AUTOINCREMENT,
                    id TEXT NOT NULL UNIQUE,
                    url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    error TEXT NOT NULL DEFAULT '',
                    model TEXT NOT NULL,
                    device TEXT NOT NULL,
                    source TEXT,
                    audio TEXT,
                    metadata TEXT,
                    folder TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(songs)")}
            if "folder" not in columns:
                db.execute("ALTER TABLE songs ADD COLUMN folder TEXT")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.database, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def songs(self) -> list[dict]:
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM songs ORDER BY position")]

    def get(self, song_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
        if row is None:
            raise ValueError("Song is no longer in this library.")
        return dict(row)

    def enqueue(
        self, text: str, model: str = DEFAULT_MODEL, device: str = DEFAULT_DEVICE
    ) -> tuple[int, int]:
        if model not in (*SPLEETER_MODELS, *UVR_MODELS) or device not in DEVICES:
            raise ValueError("Unsupported model or device.")
        device = force_device(model, device)
        videos = []
        for number, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    videos.append(youtube_url(line))
                except ValueError as error:
                    raise ValueError(f"Line {number}: {error}") from error
        if not videos:
            raise ValueError("Paste at least one YouTube video link.")
        now = datetime.now(timezone.utc).isoformat()
        count = 0
        with self.connect() as db:
            for song_id, url in videos:
                cursor = db.execute(
                    "INSERT OR IGNORE INTO songs "
                    "(id,url,title,model,device,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                    (song_id, url, url, model, device, now, now),
                )
                count += cursor.rowcount
        return count, len(videos) - count

    def update(self, song_id: str, **fields) -> None:
        allowed = {
            "title",
            "status",
            "error",
            "source",
            "audio",
            "metadata",
            "folder",
            "model",
            "device",
        }
        if not fields or not fields.keys() <= allowed:
            raise ValueError("Unsupported library update.")
        if "status" in fields and fields["status"] not in STATUSES:
            raise ValueError("Unknown queue status.")
        if "model" in fields or "device" in fields:
            current = self.get(song_id)
            model = fields.get("model", current["model"])
            device = fields.get("device", current["device"])
            if model not in (*SPLEETER_MODELS, *UVR_MODELS):
                raise ValueError("Unsupported model.")
            if device not in DEVICES:
                raise ValueError("Unsupported device.")
            fields["device"] = force_device(model, device)
        fields["updated_at"] = datetime.now(timezone.utc).isoformat()
        assignments = ", ".join(f"{name} = ?" for name in fields)
        with self.connect() as db:
            cursor = db.execute(
                f"UPDATE songs SET {assignments} WHERE id = ?", (*fields.values(), song_id)
            )
            if cursor.rowcount != 1:
                raise ValueError("Song is no longer in this library.")

    def remove(self, song_id: str) -> dict:
        """Remove a song from the library and delete its library folder."""
        song = self.get(song_id)
        folder = self.song_directory(song)
        with self.connect() as db:
            cursor = db.execute("DELETE FROM songs WHERE id = ?", (song_id,))
            if cursor.rowcount != 1:
                raise ValueError("Song is no longer in this library.")
        try:
            resolved = folder.resolve()
            library_root = self.root.resolve()
            songs_root = (library_root / "songs").resolve()
        except OSError:
            resolved = None
        if (
            resolved is not None
            and resolved != songs_root
            and resolved.is_relative_to(songs_root)
        ):
            if resolved.is_dir():
                shutil.rmtree(resolved, ignore_errors=True)
            elif resolved.exists():
                resolved.unlink(missing_ok=True)
        return song

    def clear(self) -> list[dict]:
        """Remove every song record and its folder under ``songs/``."""
        songs = self.songs()
        if not songs:
            return []
        with self.connect() as db:
            db.execute("DELETE FROM songs")
        try:
            songs_root = (self.root / "songs").resolve()
        except OSError:
            songs_root = None
        for song in songs:
            folder = self.song_directory(song)
            try:
                resolved = folder.resolve()
            except OSError:
                continue
            if (
                songs_root is not None
                and resolved != songs_root
                and resolved.is_relative_to(songs_root)
            ):
                if resolved.is_dir():
                    shutil.rmtree(resolved, ignore_errors=True)
                elif resolved.exists():
                    resolved.unlink(missing_ok=True)
        return songs

    def path(self, relative: str) -> Path:
        if not relative:
            raise ValueError("This song has no saved audio yet.")
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Song path is outside the library.")
        return path

    def relative(self, path: Path) -> str:
        return str(path.resolve().relative_to(self.root))

    def song_directory(self, song: dict | str) -> Path:
        """Folder that keeps every asset of one song (lyrics, chords, audio)."""
        if isinstance(song, str):
            song = self.get(song)
        folder = song.get("folder")
        if folder:
            candidate = (self.root / folder).resolve()
            if candidate.is_relative_to(self.root):
                return candidate
        # Backward compatibility for older libraries stored as songs/<youtube-id>.
        return self.root / "songs" / str(song["id"])

    def assign_title_folder(self, song_id: str, title: str | None = None) -> Path:
        """Move a song's folder to a per-title name and persist relative paths."""
        song = self.get(song_id)
        if song.get("folder"):
            return self.song_directory(song)
        current = self.song_directory(song)
        wanted_title = title or song["title"] or song_id
        base = (self.root / "songs").resolve()
        base.mkdir(parents=True, exist_ok=True)
        from rhythmokie.storage import safe_folder_name

        folder_name = safe_folder_name(wanted_title, fallback=song_id)
        desired = base / folder_name
        if desired != current and desired.exists():
            number = 2
            while (base / f"{folder_name} ({number})").exists():
                number += 1
            desired = base / f"{folder_name} ({number})"
        changes: dict[str, str] = {}
        if desired != current:
            if current.exists():
                current.rename(desired)
            else:
                desired.mkdir(parents=True, exist_ok=True)
            for field in ("source", "audio", "metadata"):
                value = song.get(field)
                if not value:
                    continue
                old_path = self.path(value)
                if old_path.is_relative_to(current):
                    changes[field] = self.relative(desired / old_path.relative_to(current))
        else:
            desired.mkdir(parents=True, exist_ok=True)
        changes["folder"] = self.relative(desired)
        self.update(song_id, **changes)
        return desired

    def export_backup(self, destination: Path) -> Path:
        from rhythmokie.backup import export_backup

        return export_backup(self, destination)

    def backup(self, destination: Path) -> Path:
        return self.export_backup(destination)

    def export_playlist(
        self,
        destination: Path,
        song_ids: list[str] | None = None,
        playlist_name: str | None = None,
    ) -> Path:
        from rhythmokie.share import export_playlist_pack

        return export_playlist_pack(
            self,
            destination,
            song_ids=song_ids,
            playlist_name=playlist_name,
        )

    def restore_backup(self, archive: Path) -> list[str]:
        from rhythmokie.backup import restore_backup

        return restore_backup(self, archive)

    def restore(self, archive: Path) -> list[str]:
        return self.restore_backup(archive)

    def recover(self) -> None:
        """Called once by the controller while holding the exclusive queue lock."""
        for song in self.songs():
            if song["status"] in ACTIVE_STATUSES:
                self.update(song["id"], status="queued", error="Interrupted; ready to resume.")
            elif song["status"] == "ready":
                try:
                    valid = (
                        self.path(song["audio"]).is_file() and self.path(song["metadata"]).is_file()
                    )
                except (ValueError, OSError):
                    valid = False
                if not valid:
                    self.update(
                        song["id"], status="failed", error="Saved files missing. Retry song."
                    )

    def ready_result(self, song_id: str) -> dict:
        song = self.get(song_id)
        if song["status"] != "ready":
            raise ValueError("This song is not ready yet.")
        if (
            not song.get("folder")
            and song.get("title")
            and song["title"] != song["url"]
            and self.song_directory(song).is_dir()
        ):
            # Older ready songs used songs/<youtube-id>; move them under their
            # title once so lyrics/chords/audio stay grouped together.
            try:
                self.assign_title_folder(song_id, song["title"])
                song = self.get(song_id)
            except OSError:
                pass
        audio, metadata = self.path(song["audio"]), self.path(song["metadata"])
        if not audio.is_file() or not metadata.is_file():
            raise ValueError("Saved files are missing. Retry this song to prepare it again.")
        analysis = json.loads(metadata.read_text(encoding="utf-8"))
        if (
            not isinstance(analysis, dict)
            or not {"key", "bpm", "chords", "duration"} <= analysis.keys()
        ):
            raise ValueError("Saved chord data is invalid. Retry this song.")
        if not isinstance(analysis["chords"], list):
            raise ValueError("Saved chord data is invalid. Retry this song.")

        def number(value):
            return isinstance(value, (int, float)) and math.isfinite(value)

        duration = analysis["duration"]
        if not number(duration) or duration <= 0 or not isinstance(analysis["key"], str):
            raise ValueError("Saved chord data is invalid. Retry this song.")
        if analysis["bpm"] is not None and (not number(analysis["bpm"]) or analysis["bpm"] <= 0):
            raise ValueError("Saved tempo data is invalid. Retry this song.")
        previous_end = 0
        for chord in analysis["chords"]:
            if (
                not isinstance(chord, dict)
                or not {"start", "end", "label", "confidence"} <= chord.keys()
                or not all(number(chord[key]) for key in ("start", "end", "confidence"))
                or not isinstance(chord["label"], str)
                or not (previous_end <= chord["start"] < chord["end"] <= duration + 0.01)
                or not 0 <= chord["confidence"] <= 1
            ):
                raise ValueError("Saved chord data is invalid. Retry this song.")
            previous_end = chord["end"]
        import soundfile as sf

        try:
            info = sf.info(audio)
            if info.frames <= 0:
                raise ValueError("Saved audio is empty. Retry this song.")
        except sf.LibsndfileError as error:
            raise ValueError("Saved audio is damaged. Retry this song.") from error
        folder = self.song_directory(song)
        result = {
            "action": "analyze",
            "song_id": song_id,
            "title": song["title"],
            "audio": str(audio),
            "metadata": str(metadata),
            "analysis": analysis,
            "folder": str(folder),
            "practice_ready": False,
            "lyrics_override_path": str(folder / "user_lyrics.json"),
        }
        from rhythmokie.engine.lyrics import empty_lyrics

        result["lyrics"] = empty_lyrics()
        if song["source"]:
            original = self.path(song["source"])
            if original.is_file():
                result["tracks"] = {
                    "vocal_on_rhythm_on": str(original),
                    "vocal_off_rhythm_on": str(audio),
                }
        practice_file = metadata.parent / "practice.json"
        if practice_file.is_file():
            try:
                practice = json.loads(practice_file.read_text(encoding="utf-8"))
                from rhythmokie.engine.practice import MODES, SUPPORTED_PRACTICE_VERSIONS

                if practice["version"] not in SUPPORTED_PRACTICE_VERSIONS:
                    raise ValueError("Practice files need updating.")
                tracks = {}
                for name in MODES:
                    target = (metadata.parent / practice["tracks"][name]).resolve()
                    if not target.is_relative_to(metadata.parent) or not target.is_file():
                        raise ValueError("A playback mode is missing.")
                    tracks[name] = str(target)
                stems = {}
                for name, relative in practice.get("stems", {}).items():
                    target = (metadata.parent / relative).resolve()
                    if not target.is_relative_to(metadata.parent) or not target.is_file():
                        raise ValueError(f"A {name} stem is missing.")
                    stems[name] = str(target)
                lyrics_path = (metadata.parent / practice["lyrics"]).resolve()
                if not lyrics_path.is_relative_to(metadata.parent):
                    raise ValueError("Invalid lyrics path.")
                lyrics = json.loads(lyrics_path.read_text(encoding="utf-8"))
                if not isinstance(lyrics, dict) or not isinstance(lyrics.get("segments"), list):
                    raise ValueError("Invalid lyrics data.")
                result.update(
                    action="practice",
                    tracks=tracks,
                    stems=stems,
                    separation_mode=practice.get("separation_mode", DEFAULT_MODEL),
                    lyrics=lyrics
                    if lyrics.get("status") in ("linked", "imported")
                    else empty_lyrics(),
                    lyrics_path=str(lyrics_path),
                    practice_ready=True,
                )
            except (OSError, ValueError, KeyError, TypeError) as error:
                result["practice_error"] = str(error)
        override = Path(result["lyrics_override_path"])
        if override.is_file():
            try:
                lyrics = json.loads(override.read_text(encoding="utf-8"))
                if isinstance(lyrics, dict) and isinstance(lyrics.get("segments"), list):
                    result["lyrics"] = (
                        lyrics if lyrics.get("status") in ("linked", "imported") else empty_lyrics()
                    )
            except (OSError, ValueError):
                pass
        return result
