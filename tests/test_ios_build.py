import importlib.util
import plistlib
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ios_build", PROJECT / "scripts/build_ios.py")
ios_build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ios_build)


def test_ios_artifact_names_include_version_and_architecture(tmp_path):
    build_dir = tmp_path / "build"
    assert ios_build.artifact_stem("v1.2.3") == "Rhythmokie-iOS-v1.2.3-arm64"
    assert (
        ios_build.archive_path(build_dir, "v1.2.3")
        == build_dir / "Rhythmokie-iOS-v1.2.3-arm64.xcarchive"
    )
    assert (
        ios_build.ipa_path(build_dir, "v1.2.3")
        == build_dir / "Rhythmokie-iOS-v1.2.3-arm64.ipa"
    )


def test_ios_build_archives_and_exports_versioned_ipa(tmp_path, monkeypatch):
    source = tmp_path / "source"
    (source / "apple/RhythmokiePad.xcodeproj").mkdir(parents=True)
    output = tmp_path / "build"
    calls = []
    export_options = []

    def run(command, check):
        calls.append(command)
        assert check is True
        if command[-1] == "archive":
            archive = Path(command[command.index("-archivePath") + 1])
            archive.mkdir(parents=True)
            return
        assert "-exportArchive" in command
        export_dir = Path(command[command.index("-exportPath") + 1])
        (export_dir / "RhythmokiePad.ipa").write_bytes(b"ipa fixture")
        options = Path(command[command.index("-exportOptionsPlist") + 1])
        export_options.append(plistlib.loads(options.read_bytes()))

    monkeypatch.setattr(ios_build.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(ios_build.subprocess, "run", run)
    result = ios_build.build(
        source,
        output,
        version="v1.2.3",
        method="app-store-connect",
        team_id="TEAM123",
    )
    archive = output / "Rhythmokie-iOS-v1.2.3-arm64.xcarchive"
    ipa = output / "Rhythmokie-iOS-v1.2.3-arm64.ipa"
    assert result == {"archive": archive, "ipa": ipa}
    assert archive.is_dir()
    assert ipa.read_bytes() == b"ipa fixture"
    assert not list(output.glob("*.part"))
    assert any("RhythmokiePad.xcodeproj" in item for item in calls[0])
    assert "DEVELOPMENT_TEAM=TEAM123" in calls[0]
    assert str(archive) in calls[0]
    assert export_options == [
        {"method": "app-store-connect", "signingStyle": "automatic", "teamID": "TEAM123"}
    ]


def test_ios_archive_only_skips_export(tmp_path, monkeypatch):
    source = tmp_path / "source"
    (source / "apple/RhythmokiePad.xcodeproj").mkdir(parents=True)
    calls = []

    def run(command, check):
        calls.append(command)
        Path(command[command.index("-archivePath") + 1]).mkdir(parents=True)

    monkeypatch.setattr(ios_build.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(ios_build.subprocess, "run", run)
    result = ios_build.build(source, tmp_path / "build", version="v1.2.3", archive_only=True)
    assert list(result) == ["archive"]
    assert len(calls) == 1
    assert "archive" == calls[0][-1]


def test_ios_build_refuses_non_macos_host(tmp_path, monkeypatch):
    monkeypatch.setattr(ios_build.platform, "system", lambda: "Linux")
    try:
        ios_build.build(tmp_path, tmp_path / "build", version="v1.2.3")
    except RuntimeError as error:
        assert "macOS" in str(error)
    else:
        raise AssertionError("Non-macOS host must be rejected")


def test_ios_build_docs_use_versioned_artifact_names():
    docs = (
        (PROJECT / ".rom_docker/04_how_to_build_ios_ipad_app.md").read_text(encoding="utf-8"),
        (PROJECT / "apple/README.md").read_text(encoding="utf-8"),
    )
    for text in docs:
        assert "scripts/build_ios.py" in text
        assert "Rhythmokie-iOS-<tag>-arm64.xcarchive" in text
        assert "Rhythmokie-iOS-<tag>-arm64.ipa" in text
