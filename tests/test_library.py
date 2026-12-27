import json
from pathlib import Path

import pytest

from rhythmokie.library import ACTIVE_STATUSES, Library, youtube_url

URL = "https://www.youtube.com/watch?v=aaaaaaaaaaa"


@pytest.mark.parametrize(
    "url",
    [
        URL,
        URL + "&list=playlist&t=30",
        "youtu.be/aaaaaaaaaaa?si=tracking",
        "https://music.youtube.com/watch?v=aaaaaaaaaaa",
        "https://youtube.com/shorts/aaaaaaaaaaa",
        "https://m.youtube.com/live/aaaaaaaaaaa",
        "https://youtube.com/embed/aaaaaaaaaaa",
    ],
)
def test_normalize_youtube_links(url):
    assert youtube_url(url) == ("aaaaaaaaaaa", URL)


@pytest.mark.parametrize(
    "url",
    [
        "https://youtube.com/playlist?list=playlist",
        "https://example.com/watch?v=aaaaaaaaaaa",
        "https://youtube.com.evil.test/watch?v=aaaaaaaaaaa",
        "file:///tmp/audio.wav",
        "https://youtu.be/short",
        "https://user:password@youtu.be/aaaaaaaaaaa",
        "https://youtu.be:999/aaaaaaaaaaa",
        "https://youtu.be/aaaaaaaaaaa/extra",
    ],
)
def test_reject_non_video_links(url):
    with pytest.raises(ValueError):
        youtube_url(url)


def test_deduplicate_and_persist_list(tmp_path):
    library = Library(tmp_path)
    text = f"{URL}\nhttps://youtu.be/aaaaaaaaaaa\nhttps://youtu.be/bbbbbbbbbbb\n"
    assert library.enqueue(text) == (2, 1)
    assert library.enqueue(URL) == (0, 1)
    reopened = Library(tmp_path)
    assert [song["id"] for song in reopened.songs()] == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    assert all(song["status"] == "queued" for song in reopened.songs())
    assert all(song["model"] == "spleeter-2stems" for song in reopened.songs())
    assert all(song["device"] == "cpu" for song in reopened.songs())


def test_vocals_only_model_can_be_queued_and_persisted_with_forced_cuda(tmp_path):
    library = Library(tmp_path)
    assert library.enqueue(URL, model="xlance-msr-vocals", device="cpu") == (1, 0)
    assert library.get("aaaaaaaaaaa")["model"] == "xlance-msr-vocals"
    assert library.get("aaaaaaaaaaa")["device"] == "cuda"
    library.update("aaaaaaaaaaa", model="xlance-msr", device="cpu")
    assert library.get("aaaaaaaaaaa")["model"] == "xlance-msr"
    assert library.get("aaaaaaaaaaa")["device"] == "cuda"
    library.update("aaaaaaaaaaa", model="spleeter-2stems", device="cuda")
    assert library.get("aaaaaaaaaaa")["model"] == "spleeter-2stems"
    assert library.get("aaaaaaaaaaa")["device"] == "cpu"


def test_spleeter_forces_cpu_and_library_rejects_unknown_model_or_device(tmp_path):
    library = Library(tmp_path)
    assert library.enqueue(URL, model="spleeter-2stems", device="cuda") == (1, 0)
    song = library.get("aaaaaaaaaaa")
    assert song["model"] == "spleeter-2stems" and song["device"] == "cpu"
    with pytest.raises(ValueError, match="Unsupported model or device"):
        library.enqueue(URL + "x", model="unknown", device="cpu")
    with pytest.raises(ValueError, match="Unsupported device"):
        library.update("aaaaaaaaaaa", device="tpu")
    with pytest.raises(ValueError, match="Unsupported model"):
        library.update("aaaaaaaaaaa", model="unknown")


def test_invalid_list_is_atomic(tmp_path):
    library = Library(tmp_path)
    with pytest.raises(ValueError, match="Line 2"):
        library.enqueue(URL + "\nnot-a-video")
    assert library.songs() == []


def test_recovery_and_missing_ready_files(tmp_path, save_ready):
    library = Library(tmp_path)
    library.enqueue(URL + "\nhttps://youtu.be/bbbbbbbbbbb")
    for status in ACTIVE_STATUSES:
        library.update("aaaaaaaaaaa", status=status)
        library.recover()
        assert library.get("aaaaaaaaaaa")["status"] == "queued"
    result = save_ready(library, "bbbbbbbbbbb")
    library.recover()
    assert library.get("bbbbbbbbbbb")["status"] == "ready"
    Path(result["audio"]).unlink()
    library.recover()
    assert library.get("bbbbbbbbbbb")["status"] == "failed"


def test_relative_paths_allow_library_to_move(tmp_path, save_ready):
    import shutil

    library = Library(tmp_path / "original")
    library.enqueue(URL)
    save_ready(library, "aaaaaaaaaaa")
    shutil.copytree(library.root, tmp_path / "moved")
    result = Library(tmp_path / "moved").ready_result("aaaaaaaaaaa")
    assert Path(result["audio"]).is_relative_to(tmp_path / "moved")
    with pytest.raises(ValueError, match="outside"):
        library.path("../outside.wav")


def test_malformed_chords_are_rejected(tmp_path, save_ready):
    library = Library(tmp_path)
    library.enqueue(URL)
    result = save_ready(library, "aaaaaaaaaaa")
    data = result["analysis"]
    data["chords"] = [{"start": 0, "end": 1}]
    Path(result["metadata"]).write_text(json.dumps(data))
    with pytest.raises(ValueError, match="chord data"):
        library.ready_result("aaaaaaaaaaa")


def test_old_demo_is_hidden_and_clearing_sheet_survives_restart(tmp_path, save_ready):
    from rhythmokie.engine.lyrics import empty_lyrics

    library = Library(tmp_path)
    library.enqueue(URL)
    result = save_ready(library, "aaaaaaaaaaa")
    cached = Path(result["lyrics_path"])
    cached.write_text(json.dumps({"status": "demo", "text": "old fake line", "segments": []}))
    assert library.ready_result("aaaaaaaaaaa")["lyrics"] == empty_lyrics()
    override = Path(result["lyrics_override_path"])
    linked = {
        "status": "linked",
        "source_url": "https://studiomaj7.com/songs/2156/",
        "text": "Saved lyric",
        "segments": [],
        "lines": [{"text": "Saved lyric", "chords": [{"offset": 0, "label": "C"}]}],
    }
    override.write_text(json.dumps(linked))
    assert Library(tmp_path).ready_result("aaaaaaaaaaa")["lyrics"] == linked
    override.write_text(json.dumps(empty_lyrics()))
    assert Library(tmp_path).ready_result("aaaaaaaaaaa")["lyrics"] == empty_lyrics()


def test_ready_result_defaults_legacy_practice_separation_mode_to_spleeter(tmp_path, save_ready):
    library = Library(tmp_path)
    library.enqueue(URL)
    result = save_ready(library, "aaaaaaaaaaa")
    assert result["separation_mode"] == "spleeter-2stems"


def test_remove_deletes_song_row_and_library_folder(tmp_path, save_ready):
    library = Library(tmp_path / "library")
    library.enqueue(URL)
    result = save_ready(library, "aaaaaaaaaaa", "Remove Me")
    folder = Path(result["folder"])
    assert folder.is_dir()
    removed = library.remove("aaaaaaaaaaa")
    assert removed["title"] == "Remove Me"
    assert library.songs() == []
    assert not folder.exists()
    with pytest.raises(ValueError, match="no longer"):
        library.get("aaaaaaaaaaa")


def test_clear_deletes_every_song_and_folder(tmp_path, save_ready):
    root = tmp_path / "library"
    library = Library(root)
    library.enqueue(f"{URL}\nhttps://youtu.be/bbbbbbbbbbb")
    first = save_ready(library, "aaaaaaaaaaa", "First")
    second = save_ready(library, "bbbbbbbbbbb", "Second")
    sentinel = root / "keep-me.txt"
    sentinel.write_text("unrelated", encoding="utf-8")
    removed = library.clear()
    assert sorted(song["id"] for song in removed) == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    assert library.songs() == []
    assert not Path(first["folder"]).exists()
    assert not Path(second["folder"]).exists()
    assert sentinel.read_text(encoding="utf-8") == "unrelated"
    assert library.clear() == []
