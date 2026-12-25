import shutil

import pytest

from rhythmokie.engine import prepare
from rhythmokie.engine.youtube import download_audio
from rhythmokie.library import Library

URL = "https://youtu.be/aaaaaaaaaaa"


def test_audio_download_options_and_result(tmp_path, monkeypatch):
    captured = {}

    class Downloader:
        def __init__(self, options):
            captured.update(options)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def extract_info(self, url, download):
            assert download and url.endswith("v=aaaaaaaaaaa")
            path = tmp_path / "source.m4a"
            path.write_bytes(b"audio fixture")
            return {
                "id": "aaaaaaaaaaa",
                "title": "မြန်မာ song",
                "duration": 60,
                "requested_downloads": [{"filepath": str(path)}],
            }

    monkeypatch.setattr("yt_dlp.YoutubeDL", Downloader)
    path, title = download_audio(URL, tmp_path, lambda _: None)
    assert title == "မြန်မာ song" and path.is_file()
    assert captured["format"] == "bestaudio" and captured["noplaylist"] is True
    assert captured["match_filter"]({"is_live": True})
    assert captured["match_filter"]({"duration": 1801})
    assert captured["match_filter"]({"duration": 60}) is None


def test_prepare_saves_ready_song_and_does_not_repeat(
    song,
    tmp_path,
    monkeypatch,
    fake_separator,
    fake_practice_models,
):
    library = Library(tmp_path / "library")
    library.enqueue(URL, model="htdemucs", device="cpu")
    downloads = []

    def download(url, directory, report):
        downloads.append(url)
        target = directory / "source.wav"
        shutil.copy2(song, target)
        return target, "Prepared song"

    monkeypatch.setattr(prepare, "download_audio", download)
    result = prepare.prepare_song(library.root, "aaaaaaaaaaa", lambda _: None)
    assert result["title"] == "Prepared song"
    assert library.get("aaaaaaaaaaa")["status"] == "ready"
    assert result["analysis"]["duration"] == 1
    assert prepare.prepare_song(library.root, "aaaaaaaaaaa", lambda _: None) == result
    assert len(downloads) == len(fake_separator) == 1


def test_download_failure_keeps_item_for_retry(tmp_path, monkeypatch):
    library = Library(tmp_path)
    library.enqueue(URL, model="htdemucs")

    def fail(*args):
        raise RuntimeError("Network unavailable")

    monkeypatch.setattr(prepare, "download_audio", fail)
    with pytest.raises(RuntimeError, match="Network unavailable"):
        prepare.prepare_song(library.root, "aaaaaaaaaaa", lambda _: None)
    record = library.get("aaaaaaaaaaa")
    assert record["status"] == "failed" and "Network unavailable" in record["error"]


def test_retry_reuses_downloaded_audio(
    song,
    tmp_path,
    monkeypatch,
    fake_separator,
    fake_practice_models,
):
    library = Library(tmp_path)
    library.enqueue(URL, model="htdemucs")
    target = library.root / "songs" / "aaaaaaaaaaa" / "source.wav"
    target.parent.mkdir(parents=True)
    shutil.copy2(song, target)
    library.update("aaaaaaaaaaa", status="failed", source=library.relative(target))

    def unexpected(*args):
        raise AssertionError("Should reuse downloaded audio")

    monkeypatch.setattr(prepare, "download_audio", unexpected)
    result = prepare.prepare_song(library.root, "aaaaaaaaaaa", lambda _: None)
    assert result["audio"] and library.get("aaaaaaaaaaa")["status"] == "ready"
