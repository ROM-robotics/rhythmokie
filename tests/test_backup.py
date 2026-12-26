import json
import zipfile
from pathlib import Path

import pytest

from rhythmokie.engine import prepare
from rhythmokie.library import Library

URL = "https://youtu.be/aaaaaaaaaaa"


def linked_sheet():
    return {
        "status": "linked",
        "source_url": "https://studiomaj7.com/songs/2156/",
        "segments": [],
        "text": "Saved lyric",
        "lines": [{"text": "Saved lyric", "chords": [{"offset": 0, "label": "C"}]}],
    }


def test_backup_restores_title_folder_with_lyrics_chords_and_audio(tmp_path, save_ready):
    library = Library(tmp_path / "library")
    library.enqueue(URL)
    result = save_ready(library, "aaaaaaaaaaa", "My Song")
    Path(result["lyrics_override_path"]).write_text(json.dumps(linked_sheet()), encoding="utf-8")
    backup = library.export_backup(tmp_path / "backups" / "my-backup")
    assert backup.name == "my-backup.zip" and backup.is_file()
    with zipfile.ZipFile(backup) as archive:
        names = archive.namelist()
    assert "manifest.json" in names
    assert any(name.endswith("/source.wav") or name.endswith("/instrumental.wav") for name in names)
    assert any(name.endswith("/user_lyrics.json") for name in names)
    assert any(name.endswith("/chords.json") for name in names)

    restored = Library(tmp_path / "restored")
    assert restored.restore_backup(backup) == ["aaaaaaaaaaa"]
    folder = restored.root / "songs" / "My Song"
    assert folder.is_dir()
    restored_result = restored.ready_result("aaaaaaaaaaa")
    assert restored_result["lyrics"] == linked_sheet()
    assert Path(restored_result["lyrics_override_path"]) == folder / "user_lyrics.json"
    assert Path(restored_result["audio"]).is_file()
    assert Path(restored_result["metadata"]).is_file()
    assert Path(restored_result["tracks"]["vocal_on_rhythm_on"]).is_file()
    assert "songs/My Song" in restored_result["folder"]


def test_prepare_uses_song_title_folder(
    tmp_path, song, monkeypatch, fake_separator, fake_practice_models
):
    import shutil

    library = Library(tmp_path / "library")
    library.enqueue(URL, model="htdemucs", device="cpu")

    def download(url, directory, report):
        target = directory / "source.wav"
        shutil.copy2(song, target)
        return target, "မြန်မာ Song / Title"

    monkeypatch.setattr(prepare, "download_audio", download)
    result = prepare.prepare_song(library.root, "aaaaaaaaaaa", lambda _: None)
    folder = library.root / "songs" / "မြန်မာ Song _ Title"
    assert folder.is_dir()
    assert Path(library.get("aaaaaaaaaaa")["folder"]) == Path("songs") / folder.name
    assert Path(result["lyrics_override_path"]) == folder / "user_lyrics.json"
    assert Path(result["audio"]) == folder / "vocal_off_rhythm_on.wav"
    assert Path(result["metadata"]) == folder / "chords.json"
    assert (folder / "practice.json").is_file()
    assert (folder / "source.wav").is_file()
    assert not any(
        path.name.endswith("-practice") or "-practice-" in path.name for path in folder.iterdir()
    )
    assert Path(result["folder"]) == folder


def test_restore_keeps_duplicate_titles_in_separate_folders(tmp_path, save_ready):
    first = Library(tmp_path / "first")
    first.enqueue("https://youtu.be/aaaaaaaaaaa")
    save_ready(first, "aaaaaaaaaaa", "Same Title")
    backup_one = first.export_backup(tmp_path / "one.zip")

    second = Library(tmp_path / "second")
    second.enqueue("https://youtu.be/bbbbbbbbbbb")
    save_ready(second, "bbbbbbbbbbb", "Same Title")
    backup_two = second.export_backup(tmp_path / "two.zip")

    target = Library(tmp_path / "combined")
    target.restore_backup(backup_one)
    target.restore_backup(backup_two)
    assert (target.root / "songs" / "Same Title").is_dir()
    assert (target.root / "songs" / "Same Title (2)").is_dir()
    first_result = target.ready_result("aaaaaaaaaaa")
    second_result = target.ready_result("bbbbbbbbbbb")
    assert first_result["title"] == second_result["title"] == "Same Title"
    assert first_result["folder"] != second_result["folder"]


def test_restore_rejects_unsafe_backup_paths(tmp_path):
    archive_path = tmp_path / "bad.zip"
    manifest = {
        "format": "rhythmokie-backup",
        "version": 1,
        "songs": [
            {
                "id": "aaaaaaaaaaa",
                "url": URL,
                "title": "Bad",
                "folder": "songs/Bad",
                "files": ["songs/Bad/../../escape.txt"],
            }
        ],
    }
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        archive.writestr("songs/Bad/../../escape.txt", "oops")
    library = Library(tmp_path / "library")
    with pytest.raises(ValueError, match="invalid path|invalid song folder|unsafe"):
        library.restore_backup(archive_path)
    assert not (tmp_path / "escape.txt").exists()


def test_restore_defaults_and_forces_models_and_devices(tmp_path):
    archive_path = tmp_path / "defaults.zip"
    songs = [
        {
            "id": "aaaaaaaaaaa",
            "url": "https://youtu.be/aaaaaaaaaaa",
            "title": "Old song",
            "folder": "songs/Old song",
            "files": [],
        },
        {
            "id": "bbbbbbbbbbb",
            "url": "https://youtu.be/bbbbbbbbbbb",
            "title": "GPU song",
            "folder": "songs/GPU song",
            "model": "xlance-msr",
            "device": "cpu",
            "files": [],
        },
        {
            "id": "ccccccccccc",
            "url": "https://youtu.be/ccccccccccc",
            "title": "Broken song",
            "folder": "songs/Broken song",
            "model": "removed-model",
            "device": "tpu",
            "files": [],
        },
    ]
    manifest = {
        "format": "rhythmokie-backup",
        "version": 1,
        "songs": songs,
    }
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
    library = Library(tmp_path / "library")
    assert set(library.restore_backup(archive_path)) == {
        "aaaaaaaaaaa",
        "bbbbbbbbbbb",
        "ccccccccccc",
    }
    old = library.get("aaaaaaaaaaa")
    assert old["model"] == "spleeter-2stems" and old["device"] == "cpu"
    gpu = library.get("bbbbbbbbbbb")
    assert gpu["model"] == "xlance-msr" and gpu["device"] == "cuda"
    broken = library.get("ccccccccccc")
    assert broken["model"] == "spleeter-2stems" and broken["device"] == "cpu"
