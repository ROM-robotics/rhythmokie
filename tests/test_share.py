import json
import socket
import sys
import threading
import types
import wave
import zipfile
from pathlib import Path

import pytest

from rhythmokie.backup import BACKUP_FORMAT, restore_backup
from rhythmokie.library import Library
from rhythmokie.share import (
    DEFAULT_DISCOVERY_PORT,
    SHARE_MAGIC,
    SHARE_PROTOCOL,
    ShareError,
    ShareService,
    discover_peers,
    export_playlist_pack,
    probe_peer,
    send_pack,
)

URL = "https://youtu.be/aaaaaaaaaaa"


@pytest.fixture(autouse=True)
def _fake_soundfile_if_missing(monkeypatch):
    try:
        import soundfile  # noqa: F401
    except ImportError:
        module = types.SimpleNamespace(
            info=lambda path: types.SimpleNamespace(frames=1),
            LibsndfileError=Exception,
        )
        monkeypatch.setitem(sys.modules, "soundfile", module)


@pytest.fixture(autouse=True)
def _fake_flac_conversion(monkeypatch):
    def convert(source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"fLaC" + source.read_bytes())

    monkeypatch.setattr("rhythmokie.share.convert_wav_to_flac", convert)


def _write_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(44100)
        handle.writeframes(b"\x00\x00")


def _ready_song(library: Library, song_id="aaaaaaaaaaa", title="My Song"):
    library.enqueue(f"https://youtu.be/{song_id}")
    folder = library.root / "songs" / title
    folder.mkdir(parents=True, exist_ok=True)
    for name in (
        "vocal_on_rhythm_on",
        "vocal_off_rhythm_on",
        "vocal_on_rhythm_off",
        "vocal_off_rhythm_off",
    ):
        _write_wav(folder / f"{name}.wav")
    _write_wav(folder / "stem_vocals.wav")
    analysis = {
        "key": "C Major",
        "bpm": 120,
        "duration": 2,
        "chords": [
            {"start": 0, "end": 1, "label": "C", "confidence": 0.9},
            {"start": 1, "end": 2, "label": "Am", "confidence": 0.8},
        ],
    }
    (folder / "chords.json").write_text(json.dumps(analysis), encoding="utf-8")
    lyrics = {
        "status": "none",
        "source": "",
        "source_url": "",
        "segments": [],
        "text": "",
    }
    (folder / "lyrics.json").write_text(json.dumps(lyrics), encoding="utf-8")
    practice = {
        "version": 3,
        "tracks": {
            name: f"{name}.wav"
            for name in (
                "vocal_on_rhythm_on",
                "vocal_off_rhythm_on",
                "vocal_on_rhythm_off",
                "vocal_off_rhythm_off",
            )
        },
        "stems": {"vocals": "stem_vocals.wav"},
        "lyrics": "lyrics.json",
        "separation": "Spleeter 2stems (CPU)",
        "separation_mode": "spleeter-2stems",
    }
    (folder / "practice.json").write_text(json.dumps(practice), encoding="utf-8")
    library.update(
        song_id,
        title=title,
        status="ready",
        folder=f"songs/{title}",
        audio=f"songs/{title}/vocal_off_rhythm_on.wav",
        metadata=f"songs/{title}/chords.json",
    )
    return folder


def _free_udp_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def test_export_playlist_pack_has_player_manifest_and_restores_features(tmp_path):
    library = Library(tmp_path / "library")
    _ready_song(library)
    library.enqueue("https://youtu.be/bbbbbbbbbbb")  # queued songs are not included
    progress = []
    pack = export_playlist_pack(
        library,
        tmp_path / "exports" / "my-playlist",
        song_ids=["aaaaaaaaaaa"],
        playlist_name="My Playlist",
        status=progress.append,
    )
    assert pack.suffix == ".rkpack" and pack.is_file()
    assert progress and all("FLAC" in message for message in progress)
    with zipfile.ZipFile(pack) as archive:
        assert all(info.compress_type == zipfile.ZIP_STORED for info in archive.infolist())
        manifest = json.loads(archive.read("manifest.json"))
        names = set(archive.namelist())
        assert not any(name.endswith(".wav") for name in names)
        assert manifest["format"] == BACKUP_FORMAT
        player = manifest["player"]
        assert player["format"] == "rhythmokie-playlist"
        assert player["playlist"]["name"] == "My Playlist"
        song = player["songs"][0]
        assert song["title"] == "My Song"
        assert song["audio"] == "songs/My Song/vocal_off_rhythm_on.flac"
        assert song["tracks"]["vocal_on_rhythm_on"] == "songs/My Song/vocal_on_rhythm_on.flac"
        assert song["stems"]["vocals"] == "songs/My Song/stem_vocals.flac"
        assert song["key"] == "C Major" and song["bpm"] == 120
        assert [chord["label"] for chord in song["chords"]] == ["C", "Am"]
        assert song["lyrics"]["status"] == "none"
        assert all(path in names for path in song["tracks"].values())
        assert song["audio"] in names
        practice = json.loads(archive.read("songs/My Song/practice.json"))
        assert set(practice["tracks"].values()) == {
            f"{name}.flac"
            for name in (
                "vocal_on_rhythm_on",
                "vocal_off_rhythm_on",
                "vocal_on_rhythm_off",
                "vocal_off_rhythm_off",
            )
        }
        assert practice["stems"] == {"vocals": "stem_vocals.flac"}
        assert "songs/My Song/stem_vocals.flac" in names

    restored = Library(tmp_path / "restored")
    assert restore_backup(restored, pack) == ["aaaaaaaaaaa"]
    result = restored.ready_result("aaaaaaaaaaa")
    assert result["title"] == "My Song"
    assert result["separation_mode"] == "spleeter-2stems"
    assert result["audio"].endswith("vocal_off_rhythm_on.flac")
    assert Path(result["tracks"]["vocal_on_rhythm_on"]).is_file()
    assert result["tracks"]["vocal_on_rhythm_on"].endswith(".flac")
    assert [chord["label"] for chord in result["analysis"]["chords"]] == ["C", "Am"]


def test_export_playlist_pack_rejects_unready_or_empty_library(tmp_path):
    library = Library(tmp_path / "library")
    with pytest.raises(ValueError, match="No ready songs"):
        export_playlist_pack(library, tmp_path / "empty.rkpack")
    library.enqueue(URL)
    with pytest.raises(ValueError, match="No ready songs"):
        export_playlist_pack(library, tmp_path / "queued.rkpack")
    with pytest.raises(ValueError, match="not ready"):
        export_playlist_pack(
            library,
            tmp_path / "selected.rkpack",
            song_ids=["aaaaaaaaaaa"],
        )
    with pytest.raises(ValueError, match="Unknown song"):
        export_playlist_pack(
            library,
            tmp_path / "unknown.rkpack",
            song_ids=["missing"],
        )


def test_rkshare_service_receives_and_installs_pack(tmp_path):
    source = Library(tmp_path / "source")
    _ready_song(source)
    pack = export_playlist_pack(
        source,
        tmp_path / "playlist.rkpack",
        playlist_name="WiFi Pack",
    )
    target = Library(tmp_path / "target")
    events = []
    progress = []
    service = ShareService(
        host="127.0.0.1",
        port=0,
        discovery_host="127.0.0.1",
        discovery_port=0,
        receive_handler=lambda archive, offer: {
            "songs": restore_backup(target, archive),
            "playlist": offer.get("playlist"),
        },
        on_event=events.append,
        device_name="Unit Test Desktop",
    )
    service.start()
    try:
        result = send_pack(
            "127.0.0.1",
            service.port,
            pack,
            playlist_name="WiFi Pack",
            progress=lambda sent, total: progress.append((sent, total)),
        )
        assert result["ok"] is True
        assert result["type"] == "result"
        assert result["songs"] == ["aaaaaaaaaaa"]
        assert result["playlist"] == "WiFi Pack"
        assert progress[0] == (0, pack.stat().st_size)
        assert progress[-1][0] == pack.stat().st_size
        assert target.get("aaaaaaaaaaa")["status"] == "ready"
        assert target.ready_result("aaaaaaaaaaa")["title"] == "My Song"
        # The temporary received archive is cleaned up after the handler returns.
        assert not list(tmp_path.rglob(".rhythmokie-share-*"))
    finally:
        service.stop()
    assert not service.running


def test_send_pack_can_be_cancelled_before_connecting(tmp_path):
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(ShareError, match="Send cancelled"):
        send_pack(
            "127.0.0.1",
            1,
            tmp_path / "does-not-matter.rkpack",
            cancel_event=cancel,
        )


def test_rkshare_receiver_reports_handler_failure_to_sender(tmp_path):
    source = Library(tmp_path / "source")
    _ready_song(source)
    pack = export_playlist_pack(source, tmp_path / "playlist.rkpack")

    def reject(archive, offer):
        raise ValueError("Library is read-only.")

    service = ShareService(
        host="127.0.0.1",
        port=0,
        discovery_host="127.0.0.1",
        discovery_port=0,
        receive_handler=reject,
    )
    service.start()
    try:
        with pytest.raises(ShareError, match="Library is read-only"):
            send_pack("127.0.0.1", service.port, pack)
    finally:
        service.stop()


def test_rkshare_rejects_wrong_protocol_magic(tmp_path):
    service = ShareService(
        host="127.0.0.1",
        port=0,
        discovery_host="127.0.0.1",
        discovery_port=0,
        receive_handler=lambda archive, offer: {"songs": []},
    )
    service.start()
    try:
        with socket.create_connection(("127.0.0.1", service.port), timeout=3) as sock:
            sock.sendall(b"X" * len(SHARE_MAGIC))
            # Receiver reads len(SHARE_MAGIC) bytes and replies with an error object.
            header = sock.recv(5)
            assert len(header) == 5
            length = int.from_bytes(header[:4], "big")
            payload = b""
            while len(payload) < length:
                payload += sock.recv(length - len(payload))
            reply = json.loads(payload.decode("utf-8"))
            assert reply["ok"] is False
            assert "RKSHARE/1" in reply["error"]
    finally:
        service.stop()


def test_rkshare_udp_discovery_finds_peer_and_hides_self(tmp_path):
    udp_port = _free_udp_port()
    service = ShareService(
        host="127.0.0.1",
        port=0,
        discovery_host="127.0.0.1",
        discovery_port=udp_port,
        receive_handler=lambda archive, offer: {"songs": []},
        device_name="Living Room PC",
        platform_name="desktop-linux",
        device_id="peer-1",
    )
    service.start()
    try:
        assert service.discovery_port == udp_port
        peers = discover_peers(
            discovery_port=udp_port,
            timeout=0.5,
            addresses=[("127.0.0.1", udp_port)],
            sender_id="self-probe",
        )
        assert len(peers) == 1
        peer = peers[0]
        assert peer["protocol"] == SHARE_PROTOCOL
        assert peer["id"] == "peer-1"
        assert peer["name"] == "Living Room PC"
        assert peer["platform"] == "desktop-linux"
        assert peer["address"] == "127.0.0.1"
        assert peer["port"] == service.port
        own = discover_peers(
            discovery_port=udp_port,
            timeout=0.3,
            addresses=[("127.0.0.1", udp_port)],
            sender_id="peer-1",
        )
        assert own == []
    finally:
        service.stop()


def test_rkshare_tcp_probe_finds_peer_without_broadcast(tmp_path):
    service = ShareService(
        host="127.0.0.1",
        port=0,
        discovery_host="127.0.0.1",
        discovery_port=0,
        receive_handler=lambda archive, offer: {"songs": []},
        device_name="iOS Device",
        platform_name="ios",
        device_id="ios-1",
    )
    service.start()
    try:
        peer = probe_peer("127.0.0.1", service.port, sender_id="probe-1", timeout=1.0)
        assert peer is not None
        assert peer["id"] == "ios-1"
        assert peer["name"] == "iOS Device"
        assert peer["platform"] == "ios"
        assert peer["address"] == "127.0.0.1"
        assert peer["port"] == service.port
        assert probe_peer("127.0.0.1", service.port, sender_id="ios-1", timeout=1.0) is None
    finally:
        service.stop()


def test_share_protocol_constants_are_documented_and_stable():
    assert SHARE_MAGIC == b"RHYTHMOKIE-SHARE/1\n"
    assert SHARE_PROTOCOL == "rkshare"
    assert DEFAULT_DISCOVERY_PORT != 0
    project = Path(__file__).resolve().parents[1]
    readme = (project / "README.md").read_text(encoding="utf-8")
    assert "RKSHARE/1" in readme
    assert "47830" in readme and "47831" in readme


def test_desktop_build_scripts_bundle_share_modules():
    project = Path(__file__).resolve().parents[1]
    build_app = (project / ".rom_docker/build_app.sh").read_text(encoding="utf-8")
    windows_build = (project / "scripts/build_windows.py").read_text(encoding="utf-8")
    check_models = (project / ".rom_docker/check_models.py").read_text(encoding="utf-8")
    for module in ("rhythmokie.share", "rhythmokie.ui.share_tab"):
        assert f"--hidden-import {module}" in build_app
        assert f'"{module}"' in windows_build
        assert f'"{module}"' in check_models
