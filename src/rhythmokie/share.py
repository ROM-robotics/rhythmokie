"""WiFi playlist sharing between Rhythmokie apps (RKSHARE/1).

A share pack is an uncompressed ZIP archive that is also a valid Rhythmokie
backup (``manifest.json`` with the ``rhythmokie-backup`` format). The manifest
contains an extra ``player`` section describing the ready-to-play tracks,
stems, lyrics and chord analysis so model-free players (iPad) can install the
playlist without running separation again.

Transport uses a small custom protocol over TCP:

* magic line ``RHYTHMOKIE-SHARE/1\\n``
* frames: 4-byte big-endian payload length, 1-byte type, payload
  (1 = JSON, 2 = binary chunk, 3 = end of file)
* sender offers size + SHA-256, receiver accepts, sender streams the pack,
  receiver verifies and replies with the restored song ids.

Peers are found on the same WiFi/LAN with UDP broadcast JSON discovery.
Only Python's standard library is used so the same wire format is easy to
implement on iOS.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable

from rhythmokie.backup import (
    BACKUP_FORMAT,
    BACKUP_VERSION,
    MANIFEST_NAME,
    _posix,
    _relative_to_root,
    _safe_member,
)
from rhythmokie.library import Library

SERVICE_NAME = "rhythmokie"
SHARE_FORMAT = "rhythmokie-playlist"
PLAYER_VERSION = 1
SHARE_PROTOCOL = "rkshare"
SHARE_PROTOCOL_LABEL = "RKSHARE/1"
SHARE_PROTOCOL_VERSION = 1
SHARE_MAGIC = b"RHYTHMOKIE-SHARE/1\n"
DEFAULT_SHARE_PORT = 47830
DEFAULT_DISCOVERY_PORT = 47831
MAX_FRAME_BYTES = 8 * 1024 * 1024
MAX_PACK_BYTES = 8 * 1024 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

FRAME_JSON = 1
FRAME_BINARY = 2
FRAME_END = 3
PACK_AUDIO_SUFFIX = ".flac"
FLAC_COMPRESSION_LEVEL = 8


class ShareError(RuntimeError):
    """Raised when a playlist pack or transfer fails."""


class ShareProtocolError(ShareError):
    """Raised when a peer sends an invalid RKSHARE/1 message."""


def _library(target) -> Library:
    return target if isinstance(target, Library) else Library(Path(target))


def _root_relative(library: Library, value) -> str | None:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        path = library.root / path
    try:
        relative = path.resolve().relative_to(library.root.resolve())
    except (OSError, ValueError) as error:
        raise ValueError("Song file is outside the library.") from error
    posix = PurePosixPath(*relative.parts).as_posix()
    _safe_member(posix)
    return posix


def build_player_manifest(
    library: Library,
    songs: list[dict],
    playlist_name: str,
) -> dict:
    """Build the player-facing manifest stored under ``manifest.json.player``."""
    entries: list[dict] = []
    for song in songs:
        result = library.ready_result(song["id"])
        analysis = result.get("analysis") if isinstance(result.get("analysis"), dict) else {}
        tracks: dict[str, str] = {}
        for name, path in (result.get("tracks") or {}).items():
            relative = _root_relative(library, path)
            if relative:
                tracks[str(name)] = relative
        stems: dict[str, str] = {}
        for name, path in (result.get("stems") or {}).items():
            relative = _root_relative(library, path)
            if relative:
                stems[str(name)] = relative
        audio = _root_relative(library, result["audio"])
        if not audio:
            raise ValueError(f"{song['title']} has no playable audio.")
        default_mode = "vocal_off_rhythm_on" if "vocal_off_rhythm_on" in tracks else ""
        if not default_mode and tracks:
            default_mode = next(iter(tracks))
        lyrics = result.get("lyrics") if isinstance(result.get("lyrics"), dict) else {}
        entries.append(
            {
                "id": str(song["id"]),
                "title": str(song["title"]),
                "audio": audio,
                "tracks": tracks,
                "stems": stems,
                "default_mode": default_mode,
                "duration": analysis.get("duration"),
                "key": analysis.get("key") or "",
                "bpm": analysis.get("bpm"),
                "chords": analysis.get("chords") or [],
                "lyrics": lyrics,
                "separation_mode": result.get("separation_mode") or "",
                "practice_ready": bool(result.get("practice_ready")),
            }
        )
    return {
        "format": SHARE_FORMAT,
        "version": PLAYER_VERSION,
        "playlist": {
            "name": playlist_name,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        "songs": entries,
    }


def _map_flac_relative(value: str) -> str:
    path = PurePosixPath(str(value))
    if path.suffix.lower() == ".wav":
        return path.with_suffix(PACK_AUDIO_SUFFIX).as_posix()
    return path.as_posix()


def convert_wav_to_flac(source: Path, destination: Path) -> None:
    """Losslessly convert one WAV file to FLAC with the bundled FFmpeg."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    command = [
        shutil.which("ffmpeg") or "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source),
        "-map_metadata",
        "-1",
        "-vn",
        "-c:a",
        "flac",
        "-compression_level",
        str(FLAC_COMPRESSION_LEVEL),
        "-f",
        "flac",
        str(partial),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            lines = (result.stderr or "").strip().splitlines()
            detail = lines[-1] if lines else f"ffmpeg exited with code {result.returncode}"
            raise RuntimeError(f"FLAC conversion failed for {source.name}: {detail}")
        partial.replace(destination)
    except FileNotFoundError as error:
        raise RuntimeError(
            "FFmpeg is required to convert playlist audio to FLAC."
        ) from error
    finally:
        partial.unlink(missing_ok=True)


def _rewrite_practice_for_flac(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        for field in ("tracks", "stems"):
            mapping = data.get(field)
            if isinstance(mapping, dict):
                data[field] = {
                    str(name): _map_flac_relative(str(value))
                    for name, value in mapping.items()
                }
    return data


def _write_playlist_archive(
    library: Library,
    destination: Path,
    songs: list[dict],
    player: dict,
    *,
    status: Callable[[str], None] | None = None,
) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(
        prefix=".rhythmokie-pack-", suffix=".zip", dir=destination.parent
    )
    os.close(handle)
    temporary_zip = Path(temporary_name)
    try:
        with tempfile.TemporaryDirectory(
            prefix=".rhythmokie-pack-", dir=destination.parent
        ) as workspace_name:
            workspace = Path(workspace_name)
            entries: list[dict] = []
            archive_sources: dict[str, Path] = {}
            wav_jobs: list[tuple[Path, str]] = []
            for song in songs:
                folder = library.song_directory(song)
                folder_rel = (
                    _relative_to_root(folder, library.root)
                    if folder.exists()
                    else _posix(song.get("folder") or f"songs/{song['id']}")
                )
                entry = dict(song)
                entry["folder"] = folder_rel
                for field in ("source", "audio", "metadata"):
                    entry[field] = _posix(entry.get(field))
                mapped_files: list[str] = []
                file_map: dict[str, str] = {}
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
                        mapped = _map_flac_relative(relative)
                        mapped_files.append(mapped)
                        file_map[relative] = mapped
                        if path.suffix.lower() == ".wav":
                            wav_jobs.append((path, mapped))
                        elif path.name == "practice.json":
                            target = workspace / mapped
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_text(
                                json.dumps(
                                    _rewrite_practice_for_flac(path),
                                    indent=2,
                                    ensure_ascii=False,
                                ),
                                encoding="utf-8",
                            )
                            archive_sources[mapped] = target
                        else:
                            archive_sources[mapped] = path
                entry["files"] = mapped_files
                for field in ("source", "audio"):
                    if entry.get(field) in file_map:
                        entry[field] = file_map[entry[field]]
                entries.append(entry)

            total_jobs = len(wav_jobs)
            for index, (source, mapped) in enumerate(wav_jobs, 1):
                if status:
                    convert_percent = int(index * 100 / max(1, total_jobs))
                    status(
                        f"Converting audio to FLAC ({index}/{total_jobs} · "
                        f"{convert_percent}%) · {source.name}…"
                    )
                target = workspace / mapped
                convert_wav_to_flac(source, target)
                archive_sources[mapped] = target

            player_songs = player.get("songs")
            if isinstance(player_songs, list):
                for item in player_songs:
                    if not isinstance(item, dict):
                        continue
                    if isinstance(item.get("audio"), str):
                        item["audio"] = _map_flac_relative(item["audio"])
                    for field in ("tracks", "stems"):
                        mapping = item.get(field)
                        if isinstance(mapping, dict):
                            item[field] = {
                                str(name): _map_flac_relative(str(value))
                                for name, value in mapping.items()
                            }
            manifest = {
                "format": BACKUP_FORMAT,
                "version": BACKUP_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "songs": entries,
                "player": player,
            }
            with zipfile.ZipFile(
                temporary_zip, "w", compression=zipfile.ZIP_STORED
            ) as archive:
                archive.writestr(
                    MANIFEST_NAME,
                    json.dumps(manifest, ensure_ascii=False, indent=2),
                )
                for relative, source in archive_sources.items():
                    archive.write(source, relative)
        temporary_zip.replace(destination)
    finally:
        temporary_zip.unlink(missing_ok=True)
    return destination


def export_playlist_pack(
    target,
    destination: Path,
    *,
    song_ids: list[str] | None = None,
    playlist_name: str | None = None,
    status: Callable[[str], None] | None = None,
) -> Path:
    """Export ready songs as a smaller FLAC playlist pack (stored ZIP)."""
    library = _library(target)
    all_songs = library.songs()
    if song_ids is not None:
        by_id = {song["id"]: song for song in all_songs}
        selected: list[dict] = []
        seen: set[str] = set()
        for song_id in song_ids:
            if song_id in seen:
                continue
            seen.add(song_id)
            song = by_id.get(song_id)
            if song is None:
                raise ValueError(f"Unknown song: {song_id}")
            if song.get("status") != "ready":
                raise ValueError(f"Song is not ready: {song['title']}")
            selected.append(song)
    else:
        selected = [song for song in all_songs if song.get("status") == "ready"]
    if not selected:
        raise ValueError("No ready songs to share. Prepare songs on this computer first.")
    name = (playlist_name or "").strip() or (
        f"Rhythmokie Playlist {datetime.now().strftime('%Y-%m-%d')}"
    )
    player = build_player_manifest(library, selected, name)
    destination = Path(destination).expanduser()
    if destination.suffix.lower() not in (".rkpack", ".zip"):
        destination = destination.with_suffix(".rkpack")
    return _write_playlist_archive(
        library,
        destination,
        selected,
        player,
        status=status,
    )


def _send_json(sock: socket.socket, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    _send_frame(sock, FRAME_JSON, body)


def _send_frame(sock: socket.socket, frame_type: int, payload: bytes = b"") -> None:
    if len(payload) > MAX_FRAME_BYTES:
        raise ShareProtocolError("Frame is too large.")
    sock.sendall(struct.pack(">IB", len(payload), frame_type) + payload)


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    chunks: list[bytes] = []
    remaining = count
    while remaining > 0:
        data = sock.recv(min(remaining, 65536))
        if not data:
            raise ShareProtocolError("Connection closed unexpectedly.")
        chunks.append(data)
        remaining -= len(data)
    return b"".join(chunks)


def _recv_frame(sock: socket.socket) -> tuple[int, bytes]:
    header = _recv_exact(sock, 5)
    length, frame_type = struct.unpack(">IB", header)
    if length > MAX_FRAME_BYTES:
        raise ShareProtocolError("Incoming frame is too large.")
    payload = _recv_exact(sock, length) if length else b""
    return frame_type, payload


def _recv_json(sock: socket.socket) -> dict:
    frame_type, payload = _recv_frame(sock)
    if frame_type != FRAME_JSON:
        raise ShareProtocolError("Expected a JSON frame.")
    try:
        message = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ShareProtocolError("Invalid JSON message.") from error
    if not isinstance(message, dict):
        raise ShareProtocolError("Invalid JSON message.")
    return message


def _validate_offer(offer) -> dict:
    if not isinstance(offer, dict) or offer.get("type") != "offer":
        raise ShareProtocolError("Expected a playlist offer.")
    if offer.get("protocol") != SHARE_PROTOCOL or offer.get("version") != SHARE_PROTOCOL_VERSION:
        raise ShareProtocolError("Unsupported share protocol version.")
    size = offer.get("size")
    if isinstance(size, bool) or not isinstance(size, int) or not 0 < size <= MAX_PACK_BYTES:
        raise ShareProtocolError("The playlist pack size is invalid.")
    digest = offer.get("sha256")
    if not isinstance(digest, str) or len(digest) != 64 or any(
        character not in "0123456789abcdefABCDEF" for character in digest
    ):
        raise ShareProtocolError("The playlist pack checksum is invalid.")
    normalized = dict(offer)
    normalized["size"] = size
    normalized["sha256"] = digest.lower()
    return normalized


def _read_message(sock: socket.socket) -> dict:
    magic = _recv_exact(sock, len(SHARE_MAGIC))
    if magic != SHARE_MAGIC:
        raise ShareProtocolError("This device does not speak RKSHARE/1.")
    frame_type, payload = _recv_frame(sock)
    if frame_type != FRAME_JSON:
        raise ShareProtocolError("Expected a JSON message.")
    try:
        message = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ShareProtocolError("Invalid JSON message.") from error
    if not isinstance(message, dict):
        raise ShareProtocolError("Invalid JSON message.")
    return message


def _try_send_json(sock: socket.socket, payload: dict) -> None:
    try:
        _send_json(sock, payload)
    except OSError:
        pass


def _handle_connection(
    connection: socket.socket,
    receive_handler: Callable[[Path, dict], dict] | None,
    on_event: Callable[[str], None] | None = None,
    device_info: Callable[[], dict] | None = None,
) -> None:
    temporaries: list[Path] = []
    accepted = False
    try:
        with connection:
            connection.settimeout(120.0)
            try:
                message = _read_message(connection)
                if message.get("type") == "discover":
                    if device_info is None:
                        raise ShareProtocolError("Discovery is not available on this device.")
                    _send_json(connection, device_info())
                    return
                offer = _validate_offer(message)
            except (ShareError, OSError) as error:
                _try_send_json(connection, {"type": "error", "ok": False, "error": str(error)})
                return
            _send_json(connection, {"type": "accept", "ok": True})
            accepted = True
            handle, temporary_name = tempfile.mkstemp(
                prefix=".rhythmokie-share-", suffix=".rkpack"
            )
            os.close(handle)
            temporary = Path(temporary_name)
            temporaries.append(temporary)
            try:
                hasher = hashlib.sha256()
                total = 0
                with temporary.open("wb") as writer:
                    while True:
                        frame_type, payload = _recv_frame(connection)
                        if frame_type == FRAME_END:
                            break
                        if frame_type != FRAME_BINARY:
                            raise ShareProtocolError("Unexpected frame during transfer.")
                        total += len(payload)
                        if total > offer["size"]:
                            raise ShareProtocolError("The pack is larger than offered.")
                        writer.write(payload)
                        hasher.update(payload)
                if total != offer["size"]:
                    raise ShareProtocolError("The pack size does not match the offer.")
                if hasher.hexdigest() != offer["sha256"]:
                    raise ShareProtocolError("The pack checksum does not match the offer.")
                if receive_handler is None:
                    raise ShareProtocolError("Receiving playlists is disabled on this device.")
                result = receive_handler(temporary, offer)
                if not isinstance(result, dict):
                    result = {}
                reply = {"type": "result", "ok": True}
                reply.update(result)
                _send_json(connection, reply)
                if on_event:
                    try:
                        label = offer.get("playlist") or offer.get("filename") or "Playlist"
                        on_event(f"Installed shared playlist: {label}")
                    except Exception:
                        pass
            except (ShareError, OSError, ValueError, KeyError, TypeError) as error:
                if accepted:
                    message = str(error) or "Could not install the shared playlist."
                    _try_send_json(
                        connection,
                        {"type": "result", "ok": False, "error": message},
                    )
                    if on_event:
                        try:
                            on_event(f"Rejected shared playlist: {message}")
                        except Exception:
                            pass
    except OSError:
        pass
    finally:
        for path in temporaries:
            path.unlink(missing_ok=True)


def send_pack(
    host: str,
    port: int,
    archive_path: Path,
    *,
    playlist_name: str = "",
    sender_name: str = "",
    progress: Callable[[int, int], None] | None = None,
    timeout: float = 60.0,
    result_timeout: float = 600.0,
    cancel_event: threading.Event | None = None,
) -> dict:
    """Send one playlist pack to a peer's RKSHARE/1 TCP port."""
    def check_cancel() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise ShareError("Send cancelled.")

    check_cancel()
    archive_path = Path(archive_path).expanduser()
    if not archive_path.is_file():
        raise ShareError("Playlist pack not found.")
    size = archive_path.stat().st_size
    if size <= 0 or size > MAX_PACK_BYTES:
        raise ShareError("Playlist pack size is invalid.")
    hasher = hashlib.sha256()
    with archive_path.open("rb") as reader:
        while True:
            chunk = reader.read(CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    digest = hasher.hexdigest()
    offer = {
        "type": "offer",
        "protocol": SHARE_PROTOCOL,
        "version": SHARE_PROTOCOL_VERSION,
        "format": SHARE_FORMAT,
        "playlist": playlist_name.strip() or archive_path.stem,
        "filename": archive_path.name,
        "size": size,
        "sha256": digest,
        "sender": sender_name,
    }
    with socket.create_connection((host, int(port)), timeout=timeout) as sock:
        sock.settimeout(timeout)
        check_cancel()
        sock.sendall(SHARE_MAGIC)
        _send_json(sock, offer)
        reply = _recv_json(sock)
        if not reply.get("ok") or reply.get("type") != "accept":
            raise ShareError(str(reply.get("error") or "The receiver rejected the playlist."))
        if progress:
            progress(0, size)
        sent = 0
        with archive_path.open("rb") as reader:
            while True:
                check_cancel()
                chunk = reader.read(CHUNK_SIZE)
                if not chunk:
                    break
                _send_frame(sock, FRAME_BINARY, chunk)
                sent += len(chunk)
                if progress:
                    progress(sent, size)
        check_cancel()
        _send_frame(sock, FRAME_END)
        # The receiver extracts and verifies every track before replying.
        sock.settimeout(result_timeout)
        result = _recv_json(sock)
    if not result.get("ok") or result.get("type") not in ("result", "error"):
        raise ShareError(str(result.get("error") or "The receiver could not install the playlist."))
    return result


def _valid_ipv4(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 4:
        return False
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return False
    if not all(0 <= number <= 255 for number in numbers):
        return False
    return numbers[0] not in (0, 127, 255)


def _subnet_broadcast(address: str) -> str | None:
    if not _valid_ipv4(address):
        return None
    first, second, third, _last = address.split(".")
    return f"{first}.{second}.{third}.255"


def _command_text(command: list[str]) -> str:
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=3, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return completed.stdout or ""


def _local_ipv4_addresses() -> list[str]:
    addresses: set[str] = set()
    try:
        from rhythmokie.stream import local_ip_candidates

        for address in local_ip_candidates():
            if _valid_ipv4(address):
                addresses.add(address)
    except Exception:
        pass
    try:
        for address in socket.gethostbyname_ex(socket.gethostname())[2]:
            if _valid_ipv4(address):
                addresses.add(address)
    except OSError:
        pass
    if sys.platform == "darwin":
        for line in _command_text(["/sbin/ifconfig"]).splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[0] == "inet" and _valid_ipv4(parts[1]):
                addresses.add(parts[1])
    elif sys.platform.startswith("win"):
        output = _command_text(["ipconfig"])
        for candidate in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", output):
            if _valid_ipv4(candidate):
                addresses.add(candidate)
    return sorted(addresses)


def _broadcast_addresses() -> list[str]:
    addresses = {"255.255.255.255"}
    for address in _local_ipv4_addresses():
        broadcast = _subnet_broadcast(address)
        if broadcast:
            addresses.add(broadcast)
    if sys.platform.startswith("linux"):
        try:
            import fcntl
        except ImportError:
            fcntl = None
        if fcntl is not None:
            try:
                interfaces = socket.if_nameindex()
            except OSError:
                interfaces = []
            for _index, name in interfaces:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    request = struct.pack("256s", name[:15].encode("utf-8"))
                    data = fcntl.ioctl(sock.fileno(), 0x8919, request)  # SIOCGIFBRDADDR
                    address = socket.inet_ntoa(data[20:24])
                    if _valid_ipv4(address):
                        addresses.add(address)
                except OSError:
                    continue
                finally:
                    sock.close()
    elif sys.platform == "darwin":
        for line in _command_text(["/sbin/ifconfig"]).splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[0] == "inet" and "broadcast" in parts:
                index = parts.index("broadcast")
                if index + 1 < len(parts) and _valid_ipv4(parts[index + 1]):
                    addresses.add(parts[index + 1])
    return sorted(addresses)


def _normalize_device(reply: dict, address: str, probe_id: str) -> dict | None:
    if not isinstance(reply, dict) or reply.get("type") != "device":
        return None
    if reply.get("service") != SERVICE_NAME or reply.get("protocol") != SHARE_PROTOCOL:
        return None
    if reply.get("id") == probe_id:
        return None
    tcp_port = reply.get("tcp_port")
    if isinstance(tcp_port, bool) or not isinstance(tcp_port, int) or not 1 <= tcp_port <= 65535:
        return None
    peer = dict(reply)
    peer["address"] = address
    peer["host"] = address
    peer["port"] = tcp_port
    return peer


def discover_probe_message(
    probe_id: str, sender_name: str = "Rhythmokie Desktop"
) -> dict:
    return {
        "service": SERVICE_NAME,
        "protocol": SHARE_PROTOCOL,
        "version": SHARE_PROTOCOL_VERSION,
        "type": "discover",
        "id": probe_id,
        "name": sender_name,
    }


def probe_peer(
    host: str,
    port: int = DEFAULT_SHARE_PORT,
    *,
    sender_id: str | None = None,
    sender_name: str = "Rhythmokie Desktop",
    timeout: float = 0.5,
) -> dict | None:
    """Ask one TCP address for its RKSHARE/1 device info (no broadcast needed)."""
    probe_id = sender_id or uuid.uuid4().hex
    message = discover_probe_message(probe_id, sender_name)
    try:
        with socket.create_connection((host, int(port)), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(SHARE_MAGIC)
            _send_json(sock, message)
            reply = _recv_json(sock)
    except (OSError, ShareError):
        return None
    return _normalize_device(reply, str(host), probe_id)


def _subnet_candidates() -> list[str]:
    own = set(_local_ipv4_addresses())
    prefixes: list[str] = []
    for address in sorted(own):
        first, second, third, _last = address.split(".")
        prefix = f"{first}.{second}.{third}"
        if prefix not in prefixes:
            prefixes.append(prefix)
    candidates: list[str] = []
    seen: set[str] = set()
    for prefix in prefixes:
        for host in range(1, 255):
            candidate = f"{prefix}.{host}"
            if candidate in own or candidate in seen:
                continue
            seen.add(candidate)
            candidates.append(candidate)
    return candidates


def discover_peers(
    *,
    discovery_port: int = DEFAULT_DISCOVERY_PORT,
    timeout: float = 1.5,
    addresses: list[tuple[str, int]] | None = None,
    sender_id: str | None = None,
    sender_name: str = "Rhythmokie Desktop",
    tcp_scan: bool = False,
    tcp_port: int = DEFAULT_SHARE_PORT,
) -> list[dict]:
    """Broadcast a discovery probe and return reachable RKSHARE/1 peers."""
    if addresses is None:
        targets = [(address, int(discovery_port)) for address in _broadcast_addresses()]
        targets.append(("127.0.0.1", int(discovery_port)))
    else:
        targets = [(str(host), int(port)) for host, port in addresses]
    probe_id = sender_id or uuid.uuid4().hex
    message = discover_probe_message(probe_id, sender_name)
    payload = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    peers: dict[tuple[str, int], dict] = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(("0.0.0.0", 0))
        deadline = time.monotonic() + max(0.05, float(timeout))
        probe_interval = 0.5
        next_probe = time.monotonic()
        while True:
            now = time.monotonic()
            if now >= deadline:
                break
            if now >= next_probe:
                for host, port in targets:
                    try:
                        sock.sendto(payload, (host, port))
                    except OSError:
                        continue
                next_probe = now + probe_interval
            wait_until = min(deadline, next_probe)
            remaining = wait_until - time.monotonic()
            if remaining <= 0:
                continue
            sock.settimeout(remaining)
            try:
                data, address = sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                reply = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            peer = _normalize_device(reply, address[0], probe_id)
            if peer is not None:
                peers[(peer["address"], peer["port"])] = peer
    finally:
        sock.close()
    if tcp_scan:
        candidates = _subnet_candidates()
        if candidates:
            with concurrent.futures.ThreadPoolExecutor(max_workers=64) as pool:
                futures = [
                    pool.submit(
                        probe_peer,
                        host,
                        tcp_port,
                        sender_id=probe_id,
                        sender_name=sender_name,
                    )
                    for host in candidates
                ]
                for future in concurrent.futures.as_completed(futures):
                    peer = future.result()
                    if peer is not None:
                        peers[(peer["address"], peer["port"])] = peer
    return sorted(
        peers.values(),
        key=lambda item: (str(item.get("name", "")).lower(), item["address"], item["port"]),
    )


class ShareService:
    """Owns the UDP discovery responder and TCP receiver for one app window."""

    def __init__(
        self,
        *,
        host: str = "0.0.0.0",
        port: int = DEFAULT_SHARE_PORT,
        discovery_host: str = "0.0.0.0",
        discovery_port: int = DEFAULT_DISCOVERY_PORT,
        receive_handler: Callable[[Path, dict], dict] | None = None,
        on_event: Callable[[str], None] | None = None,
        device_name: str | None = None,
        platform_name: str | None = None,
        device_id: str | None = None,
        playlist_count: Callable[[], int] | None = None,
        fallback_port: bool = True,
    ):
        self.host = host
        self._requested_port = int(port)
        self._bound_port = int(port)
        self.discovery_host = discovery_host
        self._requested_discovery_port = int(discovery_port)
        self._bound_discovery_port = int(discovery_port)
        self.receive_handler = receive_handler
        self.on_event = on_event
        self.device_name = device_name or f"{socket.gethostname()} (Desktop)"
        self.platform_name = platform_name or f"desktop-{sys.platform}"
        self.device_id = device_id or uuid.uuid4().hex
        self.playlist_count = playlist_count
        self.fallback_port = fallback_port
        self._tcp_socket: socket.socket | None = None
        self._udp_socket: socket.socket | None = None
        self._tcp_thread: threading.Thread | None = None
        self._udp_thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def port(self) -> int:
        return self._bound_port

    @property
    def discovery_port(self) -> int:
        return self._bound_discovery_port

    @property
    def running(self) -> bool:
        return (
            self._tcp_socket is not None
            and self._tcp_thread is not None
            and self._tcp_thread.is_alive()
        )

    def device_info(self) -> dict:
        count = 0
        if self.playlist_count:
            try:
                count = int(self.playlist_count())
            except Exception:
                count = 0
        from rhythmokie.stream import local_ip

        return {
            "service": SERVICE_NAME,
            "protocol": SHARE_PROTOCOL,
            "protocol_label": SHARE_PROTOCOL_LABEL,
            "version": SHARE_PROTOCOL_VERSION,
            "type": "device",
            "id": self.device_id,
            "name": self.device_name,
            "platform": self.platform_name,
            "tcp_port": self.port,
            "discovery_port": self._bound_discovery_port,
            "ip": local_ip(),
            "playlists": count,
        }

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            try:
                tcp.bind((self.host, self._requested_port))
            except OSError:
                if not self.fallback_port or self._requested_port == 0:
                    raise
                tcp.bind((self.host, 0))
            tcp.listen(8)
            tcp.settimeout(0.5)
            self._bound_port = int(tcp.getsockname()[1])
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                try:
                    udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except OSError:
                    pass
            udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            try:
                try:
                    udp.bind((self.discovery_host, self._requested_discovery_port))
                except OSError:
                    if not self.fallback_port or self._requested_discovery_port == 0:
                        raise
                    udp.bind((self.discovery_host, 0))
                udp.settimeout(0.5)
                self._bound_discovery_port = int(udp.getsockname()[1])
            except OSError:
                udp.close()
                raise
        except OSError:
            tcp.close()
            self._tcp_socket = None
            raise
        self._tcp_socket = tcp
        self._udp_socket = udp
        self._tcp_thread = threading.Thread(
            target=self._serve_tcp, name="rhythmokie-share-tcp", daemon=True
        )
        self._udp_thread = threading.Thread(
            target=self._serve_udp, name="rhythmokie-share-udp", daemon=True
        )
        self._tcp_thread.start()
        self._udp_thread.start()

    def _serve_tcp(self) -> None:
        while not self._stop.is_set():
            tcp = self._tcp_socket
            if tcp is None:
                break
            try:
                connection, _address = tcp.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(
                target=_handle_connection,
                args=(
                    connection,
                    self.receive_handler,
                    self.on_event,
                    self.device_info,
                ),
                name="rhythmokie-share-transfer",
                daemon=True,
            ).start()

    def _serve_udp(self) -> None:
        while not self._stop.is_set():
            udp = self._udp_socket
            if udp is None:
                break
            try:
                data, address = udp.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                message = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(message, dict):
                continue
            if message.get("service") != SERVICE_NAME or message.get("protocol") != SHARE_PROTOCOL:
                continue
            if message.get("type") != "discover":
                continue
            payload = json.dumps(
                self.device_info(), ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            try:
                udp.sendto(payload, address)
            except OSError:
                continue

    def stop(self) -> None:
        self._stop.set()
        for sock in (self._tcp_socket, self._udp_socket):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self._tcp_socket = None
        self._udp_socket = None
        current = threading.current_thread()
        for thread in (self._tcp_thread, self._udp_thread):
            if thread is not None and thread is not current:
                thread.join(timeout=2.0)
        self._tcp_thread = None
        self._udp_thread = None

    def __enter__(self) -> "ShareService":
        self.start()
        return self

    def __exit__(self, *args) -> None:
        self.stop()


__all__ = [
    "CHUNK_SIZE",
    "DEFAULT_DISCOVERY_PORT",
    "DEFAULT_SHARE_PORT",
    "MAX_PACK_BYTES",
    "PLAYER_VERSION",
    "SHARE_FORMAT",
    "SHARE_MAGIC",
    "SHARE_PROTOCOL",
    "SHARE_PROTOCOL_LABEL",
    "SHARE_PROTOCOL_VERSION",
    "ShareError",
    "ShareProtocolError",
    "ShareService",
    "build_player_manifest",
    "discover_peers",
    "discover_probe_message",
    "export_playlist_pack",
    "probe_peer",
    "send_pack",
]
