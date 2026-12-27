import json
import plistlib
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

from rhythmokie import share

ROOT = Path(__file__).resolve().parents[1]
APPLE = ROOT / "apple"
PROJECT = APPLE / "RhythmokiePad.xcodeproj"
APP_DIR = APPLE / "RhythmokiePad"


def _pbxproj() -> str:
    return (PROJECT / "project.pbxproj").read_text(encoding="utf-8")


def _swift(name: str) -> str:
    return (APP_DIR / name).read_text(encoding="utf-8")


def test_apple_scaffold_is_ipad_only_model_free_player():
    pbx = _pbxproj()
    assert "IPHONEOS_DEPLOYMENT_TARGET = 17.0;" in pbx
    assert "TARGETED_DEVICE_FAMILY = 2;" in pbx
    assert "SUPPORTS_MACCATALYST = NO;" in pbx
    assert "SWIFT_OBJC_BRIDGING_HEADER" not in pbx
    assert "HEADER_SEARCH_PATHS" not in pbx
    assert "Separation" not in pbx
    assert "Models" not in pbx
    for removed in ("Separation", "Resources/Models"):
        assert not (APP_DIR / removed).exists()
    assert not (APPLE / "scripts").exists()
    assert not (APPLE / "Config").exists()
    assert not list(APPLE.rglob("*.onnx"))
    assert not list(APPLE.rglob("*.mm"))
    for path in APP_DIR.rglob("*.swift"):
        text = path.read_text(encoding="utf-8")
        for forbidden in (
            "Spleeter",
            "ONNX",
            "onnxruntime",
            "yt-dlp",
            "FFmpeg",
        ):
            assert forbidden not in text, f"{forbidden} found in {path}"

    plist_path = APP_DIR / "Resources/Info.plist"
    with plist_path.open("rb") as stream:
        plist = plistlib.load(stream)
    assert plist["CFBundleIdentifier"] == "$(PRODUCT_BUNDLE_IDENTIFIER)"
    assert plist["ITSAppUsesNonExemptEncryption"] is False
    assert plist["NSLocalNetworkUsageDescription"]
    assert "audio" in plist["UIBackgroundModes"]
    orientations = plist["UISupportedInterfaceOrientations~ipad"]
    assert "UIInterfaceOrientationLandscapeLeft" in orientations
    assert "UIInterfaceOrientationLandscapeRight" in orientations


def test_apple_tabs_are_playlists_player_share_settings():
    root = _swift("Features/RootTabView.swift")
    labels = re.findall(r'Label\("([^"]+)"', root)
    assert labels == ["Playlists", "Player", "Share", "Settings"]
    for removed in (
        "LibraryView",
        "AudioOutputView",
        "AboutView",
        "Audio Output",
        "About",
        "SpleeterSeparator",
    ):
        assert removed not in root
    assert "PlaylistsView" in root
    assert "PlayerView" in root
    assert "ShareView" in root
    assert "SettingsView" in root
    settings = _swift("Features/Settings/SettingsView.swift")
    assert "RoutePickerView" in settings
    assert "BeepChannel" in settings
    assert "On-device" not in settings
    assert "Created by Rom Robotics" in settings
    player = _swift("Features/Player/PlayerView.swift")
    assert "Practice mode" in player
    assert "Vocals" in player and "Rhythm" in player
    assert "Lyrics" in player and "Chords" in player and "Stems" in player
    app_model = _swift("App/AppModel.swift")
    assert "setMode" in app_model
    assert "startAt" in app_model
    assert "importPack" in app_model


def test_apple_project_references_every_source_file_with_valid_ids():
    pbx = _pbxproj()
    source_files = sorted(
        path.relative_to(APP_DIR).name
        for path in APP_DIR.rglob("*")
        if path.suffix in {".swift", ".h", ".mm"}
    )
    assert source_files
    for name in source_files:
        assert name in pbx, f"{name} is missing from project.pbxproj"
    expected_tests = (
        "BeepGeneratorTests.swift",
        "PlaylistPackTests.swift",
        "ShareProtocolTests.swift",
    )
    for name in expected_tests:
        assert (APPLE / "RhythmokiePadTests" / name).is_file()
        assert name in pbx
    for name in ("ZipArchive.swift", "PlaylistPack.swift", "ShareReceiver.swift"):
        assert name in source_files
    assert "Assets.xcassets" in pbx
    assert "Info.plist" in pbx
    assert pbx.count("{") == pbx.count("}")
    assert pbx.count("(") == pbx.count(")")
    defined_ids = re.findall(
        r"^\t\t([0-9A-F]{24})(?: /\* .*? \*/)? = \{", pbx, re.M
    )
    assert len(defined_ids) == len(set(defined_ids)), (
        "project.pbxproj has duplicate object IDs"
    )
    defined = set(defined_ids)
    referenced = set(re.findall(r"\b([0-9A-F]{24})\b", pbx))
    assert referenced <= defined
    # Every PBXBuildFile must point at a declared PBXFileReference.
    file_refs = set(
        re.findall(
            r"^\t\t([0-9A-F]{24}) /\* .*? \*/ = \{isa = PBXFileReference;",
            pbx,
            re.M,
        )
    )
    build_refs = set(re.findall(r"fileRef = ([0-9A-F]{24})", pbx))
    assert build_refs
    assert build_refs <= file_refs


def test_apple_shared_scheme_targets_match_project():
    pbx = _pbxproj()
    ids = set(re.findall(r"\b([0-9A-F]{24})\b", pbx))
    scheme_path = (
        PROJECT
        / "xcshareddata/xcschemes/RhythmokiePad.xcscheme"
    )
    tree = ET.parse(scheme_path)
    scheme_ids = {
        element.attrib["BlueprintIdentifier"]
        for element in tree.iter("BuildableReference")
    }
    assert scheme_ids
    assert scheme_ids <= ids


def test_apple_share_protocol_matches_desktop_share_module():
    swift = _swift("Transport/ShareReceiver.swift")
    assert share.SHARE_MAGIC.decode("utf-8").strip() in swift
    assert f'protocolName = "{share.SHARE_PROTOCOL}"' in swift
    assert f"protocolVersion = {share.SHARE_PROTOCOL_VERSION}" in swift
    assert f"tcpPort: UInt16 = {share.DEFAULT_SHARE_PORT}" in swift
    assert f"discoveryPort: UInt16 = {share.DEFAULT_DISCOVERY_PORT}" in swift
    assert f"maxFrameBytes = {share.MAX_FRAME_BYTES // (1024 * 1024)} * 1024 * 1024" in swift
    assert f"frameJSON: UInt8 = {share.FRAME_JSON}" in swift
    assert f"frameBinary: UInt8 = {share.FRAME_BINARY}" in swift
    assert f"frameEnd: UInt8 = {share.FRAME_END}" in swift
    for token in ("SHA256", "RKSHARE/1", "rkshare"):
        assert token in swift
    assert "NSLocalNetworkUsageDescription" in plistlib.loads(
        (APP_DIR / "Resources/Info.plist").read_bytes()
    )


def test_apple_pack_parser_expects_desktop_player_manifest_shape():
    swift = _swift("Transport/PlaylistPack.swift")
    assert 'player["format"]' in swift
    assert '"rhythmokie-playlist"' in swift
    assert f"supportedVersion = {share.PLAYER_VERSION}" in swift
    for key in (
        "id",
        "title",
        "audio",
        "tracks",
        "stems",
        "default_mode",
        "duration",
        "key",
        "bpm",
        "chords",
        "lyrics",
        "separation_mode",
        "practice_ready",
    ):
        assert f'"{key}"' in swift, f"{key} missing from Swift pack parser"
    zip_swift = _swift("Transport/ZipArchive.swift")
    assert "compressionMethod == 0" in zip_swift
    assert "0x0403_4B50" in zip_swift
    assert "0x0201_4B50" in zip_swift
    assert "0x50, 0x4B, 0x05, 0x06" in zip_swift
    assert "0x0505_4B50" not in zip_swift
    # The desktop exporter stores packs uncompressed so the iPad reader works.
    export_source = (ROOT / "src/rhythmokie/share.py").read_text(encoding="utf-8")
    assert "compression=zipfile.ZIP_STORED" in export_source


def test_apple_playlist_parser_has_mode_fallback_and_storage():
    playlist = _swift("App/Playlist.swift")
    for mode in (
        "vocal_on_rhythm_on",
        "vocal_off_rhythm_on",
        "vocal_on_rhythm_off",
        "vocal_off_rhythm_off",
    ):
        assert mode in playlist
    assert "func trackPath(for mode: SongMode)" in playlist
    assert "func importPack(from source: URL)" in playlist
    assert "func importAudio(from source: URL)" in playlist
    assert "func removePlaylist" in playlist
    assert "func removeSong" in playlist

    engine = _swift("Audio/PlaybackEngine.swift")
    assert "func load(" in engine
    assert "startAt: Double = 0" in engine
    assert "autoplay: Bool = false" in engine
    assert "AVAudioPlayerNode" in engine


def test_apple_app_icon_is_1024_square_png():
    icon = (
        APP_DIR
        / "Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png"
    )
    header = icon.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", header[16:24])
    assert (width, height) == (1024, 1024)
    contents = json.loads(
        (icon.parent / "Contents.json").read_text(encoding="utf-8")
    )
    assert contents["images"][0]["filename"] == "AppIcon-1024.png"


def test_apple_readme_documents_model_free_player_and_rkshare():
    readme = (APPLE / "README.md").read_text(encoding="utf-8")
    for expected in (
        "Playlists",
        "Player",
        "Share",
        "Settings",
        "RKSHARE/1",
        "47830",
        "47831",
        ".rkpack",
        "model",
    ):
        assert expected in readme
    for stale in (
        "fetch_spleeter_models",
        "SpleeterSeparator",
        "SpleeterONNXBridge",
        "fetch_spleeter",
    ):
        assert stale not in readme
