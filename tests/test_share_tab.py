import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from rhythmokie.ui import share_tab as share_tab_module
from rhythmokie.ui.share_tab import ShareTab


class FakeLibrary:
    def __init__(self, root: Path):
        self.root = root
        self.rows: list[dict] = []

    def songs(self):
        return list(self.rows)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def share_tab(app, tmp_path, monkeypatch):
    monkeypatch.setenv("RHYTHMOKIE_SHARE_PORT", "0")
    monkeypatch.setenv("RHYTHMOKIE_SHARE_DISCOVERY_PORT", "0")
    settings = QSettings()
    previous_enabled = settings.value("share/enabled")
    settings.remove("share/enabled")
    library = FakeLibrary(tmp_path / "library")
    library.root.mkdir()
    tab = ShareTab(library_provider=lambda: library)
    yield tab, library
    tab.shutdown()
    tab._stop_service()
    tab.deleteLater()
    app.processEvents()
    if previous_enabled is None:
        settings.remove("share/enabled")
    else:
        settings.setValue("share/enabled", previous_enabled)


def _ready(song_id: str, title: str) -> dict:
    return {"id": song_id, "title": title, "status": "ready"}


def _wait_export(tab: ShareTab, app, timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while tab._exporting and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    assert not tab._exporting


def test_share_tab_select_all_is_checked_by_default_and_tracks_items(share_tab, app):
    tab, library = share_tab
    assert tab.select_all.text() == "Select all"
    assert tab.select_all.isChecked()
    assert tab.songs_list.count() == 1  # placeholder when the library is empty
    library.rows = [
        _ready("aaaaaaaaaaa", "First"),
        _ready("bbbbbbbbbbb", "Second"),
        {"id": "ccccccccccc", "title": "Not ready", "status": "failed"},
    ]
    tab.refresh_songs()
    app.processEvents()
    assert tab.songs_list.count() == 2
    assert tab.select_all.isChecked()
    assert tab._checked_song_ids() == ["aaaaaaaaaaa", "bbbbbbbbbbb"]

    tab.select_all.setChecked(False)
    assert tab._checked_song_ids() == []
    assert all(
        tab.songs_list.item(row).checkState() == Qt.CheckState.Unchecked
        for row in range(tab.songs_list.count())
    )

    tab.select_all.setChecked(True)
    assert tab._checked_song_ids() == ["aaaaaaaaaaa", "bbbbbbbbbbb"]

    tab.songs_list.item(1).setCheckState(Qt.CheckState.Unchecked)
    app.processEvents()
    assert not tab.select_all.isChecked()
    assert tab._checked_song_ids() == ["aaaaaaaaaaa"]

    tab.refresh_songs()
    assert not tab.select_all.isChecked()
    assert tab._checked_song_ids() == ["aaaaaaaaaaa"]

    tab.select_all.setChecked(True)
    assert tab._checked_song_ids() == ["aaaaaaaaaaa", "bbbbbbbbbbb"]


def test_share_tab_export_uses_checked_songs_and_deselecting_all_blocks_export(
    share_tab, app, tmp_path, monkeypatch
):
    tab, library = share_tab
    library.rows = [
        _ready("aaaaaaaaaaa", "First"),
        _ready("bbbbbbbbbbb", "Second"),
    ]
    tab.refresh_songs()
    app.processEvents()
    calls = []

    def fake_export(lib, destination, *, song_ids, playlist_name, status=None):
        calls.append(list(song_ids))
        destination = Path(destination)
        destination.write_bytes(b"pack")
        return destination

    monkeypatch.setattr(share_tab_module, "export_playlist_pack", fake_export)
    monkeypatch.setattr(
        share_tab_module.QFileDialog,
        "getSaveFileName",
        staticmethod(lambda *args, **kwargs: (str(tmp_path / "out.rkpack"), "")),
    )
    tab.songs_list.item(0).setCheckState(Qt.CheckState.Unchecked)
    app.processEvents()
    tab._export_zip()
    _wait_export(tab, app)
    assert calls == [["bbbbbbbbbbb"]]
    assert "Exported 1 song(s)" in tab.activity.text()

    tab.select_all.setChecked(True)
    tab.select_all.setChecked(False)
    tab._export_zip()
    app.processEvents()
    assert len(calls) == 1
    assert "Select at least one ready song" in tab.activity.text()


def test_share_tab_shows_send_progress_and_can_cancel(share_tab, app):
    tab, _library = share_tab
    assert not tab.send_progress_bar.isVisible()
    assert not tab.cancel_send_button.isVisible()
    tab._sending = True
    tab._send_cancel = threading.Event()
    tab._send_label = "'Test' → iPad"
    tab.send_progress.emit(512 * 1024 * 1024, 1024 * 1024 * 1024)
    app.processEvents()
    assert tab.send_progress_bar.value() == 500
    assert "512.0 / 1024.0 MB" in tab.activity.text()
    assert "(50%)" in tab.activity.text()
    tab.cancel_send_button.setEnabled(True)
    tab._cancel_send()
    assert tab._send_cancel.is_set()
    assert "Cancelling" in tab.activity.text()
    tab._sending = False
