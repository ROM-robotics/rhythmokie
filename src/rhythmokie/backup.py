"""ZIP backup and restore for songs, lyrics, chords and generated audio."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from rhythmokie.engine.model_ids import (
    DEFAULT_DEVICE,
    DEFAULT_MODEL,
    DEVICES,
    SPLEETER_MODELS,
    UVR_MODELS,
    force_device,
)
from rhythmokie.library import ACTIVE_STATUSES, STATUSES, Library
from rhythmokie.storage import unique_folder

BACKUP_FORMAT = "rhythmokie-backup"
BACKUP_VERSION = 1
MANIFEST_NAME = "manifest.json"
PATH_FIELDS = ("source", "audio", "metadata")


def _library(target) -> Library:
    return target if isinstance(target, Library) else Library(Path(target))


def _posix(value: str | None) -> str | None:
    if not value:
        return value
    return PurePosixPath(str(value).replace("\\", "/")).as_posix()


def _relative_to_root(path: Path, root: Path) -> str:
    return PurePosixPath(path.resolve().relative_to(root.resolve()).as_posix()).as_posix()


def _zipname(destination: Path) -> Path:
    destination = Path(destination).expanduser()
    if destination.suffix.lower() not in (".zip", ".rkpack"):
        destination = destination.with_name(destination.name + ".zip")
    return destination


def write_archive(
    library: Library,
    destination: Path,
    songs: list[dict],
    *,
    extra_manifest: dict | None = None,
    compression: int = zipfile.ZIP_DEFLATED,
) -> Path:
    """Write the given library songs to a backup-compatible ZIP archive."""
    destination = _zipname(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    files_to_add: dict[str, Path] = {}
    for song in songs:
        folder = library.song_directory(song)
        folder_rel = (
            _relative_to_root(folder, library.root)
            if folder.exists()
            else _posix(song.get("folder") or f"songs/{song['id']}")
        )
        entry = dict(song)
        entry["folder"] = folder_rel
        for field in PATH_FIELDS:
            entry[field] = _posix(entry.get(field))
        files = []
        if folder.is_dir():
            for path in sorted(folder.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                try:
                    resolved = path.resolve()
                    resolved.relative_to(library.root)
                except (OSError, ValueError):
                    continue
                relative = _relative_to_root(path, library.root)
                files.append(relative)
                files_to_add[relative] = path
        entry["files"] = files
        entries.append(entry)
    manifest = {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "songs": entries,
    }
    if extra_manifest:
        manifest.update(extra_manifest)
    handle, temporary_name = tempfile.mkstemp(
        prefix=".rhythmokie-backup-", suffix=".zip", dir=destination.parent
    )
    os.close(handle)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=compression) as archive:
            archive.writestr(
                MANIFEST_NAME,
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
            for relative, path in files_to_add.items():
                archive.write(path, relative)
        temporary.replace(destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return destination


def export_backup(target, destination: Path) -> Path:
    """Write all library songs (audio, lyrics, chords, AI outputs) to a ZIP."""
    library = _library(target)
    return write_archive(library, destination, library.songs())


def _safe_member(name: str) -> PurePosixPath:
    if not name or "\\" in name:
        raise ValueError("The backup contains an invalid path.")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("The backup contains an unsafe path.")
    return path


def _validate_manifest(manifest) -> list[dict]:
    if not isinstance(manifest, dict) or manifest.get("format") != BACKUP_FORMAT:
        raise ValueError("This is not a Rhythmokie data backup.")
    if manifest.get("version") != BACKUP_VERSION:
        raise ValueError("This backup version is not supported.")
    songs = manifest.get("songs")
    if not isinstance(songs, list):
        raise ValueError("The backup manifest is invalid.")
    for entry in songs:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or not entry["id"]
            or not isinstance(entry.get("url"), str)
            or not entry.get("url")
            or not isinstance(entry.get("title"), str)
        ):
            raise ValueError("The backup manifest is invalid.")
        folder = _safe_member(_posix(entry.get("folder") or f"songs/{entry['id']}"))
        if folder.parts[0] != "songs":
            raise ValueError("The backup contains an invalid song folder.")
        files = entry.get("files") or []
        if not isinstance(files, list):
            raise ValueError("The backup manifest is invalid.")
        for item in files:
            path = _safe_member(item)
            if path != folder and folder not in path.parents:
                raise ValueError("The backup contains a file outside a song folder.")
    return songs


def _copy_files(temporary: Path, entry: dict, old_folder: PurePosixPath, target: Path) -> None:
    for item in entry.get("files") or []:
        relative = _safe_member(item)
        source = temporary.joinpath(*relative.parts)
        if not source.is_file():
            raise ValueError("The backup is incomplete: a song file is missing.")
        inner = relative.relative_to(old_folder)
        destination = target.joinpath(*inner.parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def restore_backup(target, archive: Path) -> list[str]:
    """Restore song folders and library records from a backup ZIP."""
    library = _library(target)
    archive = Path(archive).expanduser()
    if not archive.is_file():
        raise ValueError("Backup ZIP not found.")
    restored: list[str] = []
    with tempfile.TemporaryDirectory(prefix=".restore-", dir=library.root) as temporary:
        temporary_root = Path(temporary)
        with zipfile.ZipFile(archive, "r") as source:
            names = source.namelist()
            for name in names:
                _safe_member(name)
            try:
                raw_manifest = source.read(MANIFEST_NAME)
            except KeyError as error:
                raise ValueError("Backup manifest is missing.") from error
            try:
                manifest = json.loads(raw_manifest.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("Backup manifest is invalid.") from error
            songs = _validate_manifest(manifest)
            listed = {_safe_member(name).as_posix() for name in names if not name.endswith("/")}
            required = {MANIFEST_NAME}
            for entry in songs:
                required.update(_safe_member(item).as_posix() for item in entry.get("files", []))
            if not required <= listed:
                raise ValueError("The backup is incomplete: some files are missing.")
            for info in source.infolist():
                if info.is_dir() or info.filename == MANIFEST_NAME:
                    continue
                relative = _safe_member(info.filename)
                destination = temporary_root.joinpath(*relative.parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with source.open(info) as reader, destination.open("wb") as writer:
                    shutil.copyfileobj(reader, writer)

        songs_base = library.root / "songs"
        songs_base.mkdir(parents=True, exist_ok=True)
        for entry in songs:
            song_id = entry["id"]
            title = entry["title"]
            old_folder = _safe_member(_posix(entry.get("folder") or f"songs/{song_id}"))
            try:
                existing = library.get(song_id)
            except ValueError:
                existing = None
            already_title_named = old_folder.name != song_id
            if existing is not None and existing.get("folder"):
                target_folder = library.song_directory(existing)
            elif already_title_named and old_folder.parent == PurePosixPath("songs"):
                candidate = library.root.joinpath(*old_folder.parts).resolve()
                if not candidate.exists() or (
                    existing is not None and candidate == library.song_directory(existing)
                ):
                    target_folder = candidate
                else:
                    target_folder = unique_folder(songs_base, old_folder.name, song_id)
            else:
                target_folder = unique_folder(songs_base, title, song_id)
            target_folder.mkdir(parents=True, exist_ok=True)
            _copy_files(temporary_root, entry, old_folder, target_folder)
            target_rel = PurePosixPath(target_folder.resolve().relative_to(library.root).as_posix())

            def remap(value: str | None) -> str | None:
                if not value:
                    return value
                relative = _safe_member(_posix(value))
                if relative == old_folder or old_folder in relative.parents:
                    relative = target_rel / relative.relative_to(old_folder)
                return str(Path(*relative.parts))

            restored_model = entry.get("model") or DEFAULT_MODEL
            if restored_model not in (*SPLEETER_MODELS, *UVR_MODELS):
                restored_model = DEFAULT_MODEL
            requested_device = entry.get("device") or DEFAULT_DEVICE
            if requested_device not in DEVICES:
                requested_device = DEFAULT_DEVICE
            restored_device = force_device(restored_model, requested_device)
            fields = {
                "id": song_id,
                "url": entry["url"],
                "title": title,
                "status": entry.get("status") or "queued",
                "error": entry.get("error") or "",
                "model": restored_model,
                "device": restored_device,
                "source": remap(entry.get("source")),
                "audio": remap(entry.get("audio")),
                "metadata": remap(entry.get("metadata")),
                "folder": str(Path(*target_rel.parts)),
                "created_at": entry.get("created_at") or datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            if fields["status"] not in STATUSES:
                fields["status"] = "queued"
            if fields["status"] in ACTIVE_STATUSES:
                fields["status"] = "queued"
                fields["error"] = "Restored unfinished song; ready to resume."
            with library.connect() as db:
                row = db.execute("SELECT id FROM songs WHERE id = ?", (song_id,)).fetchone()
                by_url = db.execute(
                    "SELECT id FROM songs WHERE url = ?", (fields["url"],)
                ).fetchone()
                if row is not None:
                    assignments = ", ".join(f"{name} = ?" for name in fields if name != "id")
                    values = [value for name, value in fields.items() if name != "id"]
                    db.execute(f"UPDATE songs SET {assignments} WHERE id = ?", (*values, song_id))
                elif by_url is not None:
                    assignments = ", ".join(
                        f"{name} = ?" for name in fields if name not in ("id", "created_at")
                    )
                    values = [
                        value for name, value in fields.items() if name not in ("id", "created_at")
                    ]
                    db.execute(
                        f"UPDATE songs SET {assignments}, id = ? WHERE id = ?",
                        (*values, song_id, by_url["id"]),
                    )
                else:
                    columns = ", ".join(fields)
                    placeholders = ", ".join("?" for _ in fields)
                    db.execute(
                        f"INSERT INTO songs ({columns}) VALUES ({placeholders})",
                        tuple(fields.values()),
                    )
            restored.append(song_id)
    library.recover()
    return restored


__all__ = [
    "BACKUP_FORMAT",
    "BACKUP_VERSION",
    "export_backup",
    "restore_backup",
    "write_archive",
]
