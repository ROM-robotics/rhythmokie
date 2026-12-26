import sys
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QProcess, QTimer
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication

from rhythmokie.ui.jobs import JobRunner
from rhythmokie.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def until(app, predicate, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Timed out waiting for Qt event")


def test_window_file_result_keeps_chords_in_song_window(app, song, tmp_path, monkeypatch):
    monkeypatch.setattr("rhythmokie.support.gpu_ready", lambda *args, **kwargs: True)
    window = MainWindow(library_root=tmp_path / "library")
    assert window.model.count() == 3
    assert window.model.itemData(0) == "spleeter-2stems"
    assert window.model.itemData(1) == "xlance-msr"
    assert window.model.itemData(2) == "xlance-msr-vocals"
    assert window.device.currentData() == "cpu"
    assert not window.device.isEnabled()
    assert window.library_panel.options() == ("spleeter-2stems", "cpu")
    window.model.setCurrentIndex(1)
    assert window.device.currentData() == "cuda"
    assert window.library_panel.options() == ("xlance-msr", "cuda")
    window.model.setCurrentIndex(2)
    assert window.device.currentData() == "cuda"
    assert window.library_panel.options() == ("xlance-msr-vocals", "cuda")
    window.model.setCurrentIndex(0)
    assert window.device.currentData() == "cpu"
    assert all(not button.isEnabled() for button in window.action_buttons)
    window.load_source(song)
    assert all(button.isEnabled() for button in window.action_buttons)
    assert window.track.count() == 1
    window._set_busy(True)
    assert not window.open_button.isEnabled() and window.cancel_button.isEnabled()
    window._completed(
        {
            "action": "analyze",
            "audio": str(song),
            "folder": str(tmp_path),
            "analysis": {
                "key": "C Major",
                "bpm": 120,
                "chords": [
                    {"start": 0, "end": 1, "label": "C", "confidence": 0.9},
                ],
            },
        }
    )
    window._job_finished()
    window._open_song_window(window._current_result)
    assert window.track.count() == 2
    assert window.song_window.current.text() == "C"
    assert not hasattr(window, "table") and not hasattr(window, "summary")
    assert window.folder_button.isEnabled()
    window.load_source(song)
    assert window.track.count() == 1
    assert not window.folder_button.isEnabled()
    window.close()
    app.processEvents()


def test_cancel_stops_process_and_allows_reuse(app):
    runner = JobRunner()
    cancellations = []
    runner.cancelled.connect(lambda: cancellations.append(True))
    runner._settled = False
    runner.process.start(sys.executable, ["-c", "import time; time.sleep(30)"])
    until(app, lambda: runner.process.state() == QProcess.ProcessState.Running)
    runner.cancel()
    until(app, lambda: not runner.busy)
    assert cancellations == [True]
    assert runner.process.state() == QProcess.ProcessState.NotRunning
    runner.start(["--help"])
    until(app, lambda: not runner.busy)


def test_window_close_cancels_active_job(app, tmp_path):
    window = MainWindow(library_root=tmp_path / "library")
    window.show()
    window.runner._settled = False
    window.runner.process.start(sys.executable, ["-c", "import time; time.sleep(30)"])
    until(app, lambda: window.runner.process.state() == QProcess.ProcessState.Running)
    QTimer.singleShot(0, window.close)
    until(app, lambda: not window.isVisible())
    assert not window.runner.busy


def test_ready_library_song_loads_chords_and_survives_restart(
    app, tmp_path, save_ready, monkeypatch
):
    root = tmp_path / "library"
    window = MainWindow(library_root=root)
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa\nhttps://youtu.be/bbbbbbbbbbb")
    save_ready(library, "aaaaaaaaaaa", "First song")
    save_ready(library, "bbbbbbbbbbb", "Second song")
    played = []
    monkeypatch.setattr(window.player, "play", lambda: played.append(True))
    window.library_panel.refresh()
    window.library_panel.table.selectRow(0)
    window.library_panel.sing_button.click()
    assert played == [True]
    assert "First song" in window.track.currentText()
    assert window.song_window.current.text() == "C"
    window._position_changed(750)
    assert window.song_window.current.text() == "Am"
    window._queue_activity(True)
    window.library_panel.table.selectRow(1)
    window.library_panel.sing_button.click()
    assert "Second song" in window.track.currentText() and window.track.count() == 4
    assert window.song_window is not None and window.song_window.isVisible()
    assert "imported timestamps" in window.song_window.info.text()
    assert "Last lyric line" in window.song_window.document.toPlainText()
    assert window._queue_busy and window.progress.maximum() == 100
    window._queue_activity(False)
    window.close()
    app.processEvents()
    reopened = MainWindow(library_root=root)
    assert len(reopened.library_panel.rows) == 2
    assert all(song["status"] == "ready" for song in reopened.library_panel.rows)
    reopened.close()


def test_vocal_and_rhythm_toggles_preserve_playback_position(app, tmp_path, save_ready):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    window._completed(result)
    until(app, lambda: window.player.duration() > 0)
    window.player.setPosition(450)
    window.vocal_button.click()
    until(app, lambda: window._pending_seek is None)
    assert window.player.source().toLocalFile() == result["tracks"]["vocal_on_rhythm_on"]
    assert abs(window.player.position() - 450) < 20
    window.rhythm_button.click()
    until(app, lambda: window._pending_seek is None)
    assert window.player.source().toLocalFile() == result["tracks"]["vocal_on_rhythm_off"]
    assert abs(window.player.position() - 450) < 20
    window.vocal_button.click()
    until(app, lambda: window._pending_seek is None)
    assert window.player.source().toLocalFile() == result["tracks"]["vocal_off_rhythm_off"]
    window.close()


def test_imported_full_lyrics_are_saved_and_rendered_as_text(
    app, tmp_path, save_ready, monkeypatch
):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    monkeypatch.setattr(window.player, "play", lambda: None)
    window._library_song_selected(result)
    lyrics = {"status": "imported", "segments": [], "text": "<b>Literal lyrics</b>\nFinal line"}
    window._import_lyrics(lyrics)
    assert "<b>Literal lyrics</b>" in window.song_window.document.toPlainText()
    assert "Final line" in window.song_window.document.toPlainText()
    assert library.ready_result("aaaaaaaaaaa")["lyrics"] == lyrics
    window.close()


def test_old_song_waits_for_queue_then_upgrades_automatically(
    app, tmp_path, save_ready, monkeypatch
):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    result["practice_ready"] = False
    upgrades = []
    monkeypatch.setattr(window.player, "play", lambda: None)
    monkeypatch.setattr(window, "_upgrade_practice", upgrades.append)
    window._queue_activity(True)
    window._library_song_selected(result)
    assert window.song_window.isVisible() and not upgrades
    window._queue_activity(False)
    assert upgrades == [result]
    window.close()


def linked_sheet():
    return {
        "status": "linked",
        "source_url": "https://studiomaj7.com/songs/2156/",
        "segments": [],
        "text": "First line\nLast line",
        "lines": [
            {"text": "First line", "chords": [{"offset": 0, "label": "Cmaj7"}]},
            {"text": "Last line", "chords": [{"offset": 0, "label": "Am"}]},
        ],
    }


def test_link_sheet_animates_source_and_ai_chords_and_stop_resets(
    app, tmp_path, save_ready, monkeypatch
):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    monkeypatch.setattr(window.player, "play", lambda: None)
    window._library_song_selected(result)
    window._import_lyrics(linked_sheet())
    sheet = window.song_window
    sheet.position_changed(0)
    assert sheet.current.text() == "C" and sheet.source_current.text() == "Cmaj7"
    sheet.position_changed(750)
    assert sheet.current.text() == sheet.source_current.text() == "Am"
    assert "Last line" in sheet.document.toPlainText()
    assert sheet.document.extraSelections() and sheet.ai_document.extraSelections()
    assert sheet.current.animation.duration() > 0 and sheet.source_current.animation.duration() > 0
    until(app, lambda: window.player.duration() > 0)
    window.player.setPosition(300)
    sheet.line_select.setCurrentIndex(1)
    sheet.sync_button.click()
    assert library.ready_result("aaaaaaaaaaa")["lyrics"]["sync_points"] == [
        {"line": 1, "time": 0.3}
    ]
    window.player.setPosition(600)
    window._pending_seek = (600, True)
    sheet.stop_button.click()
    assert window._pending_seek is None and window.player.position() == 0
    assert window.player.playbackState() == QMediaPlayer.PlaybackState.StoppedState
    assert window.play_button.text() == sheet.play_button.text() == "Play"
    window.clear_sheet_button.click()
    assert not library.ready_result("aaaaaaaaaaa")["lyrics"]["text"]
    assert sheet.document.isHidden() and sheet.sheet_current_panel.isHidden()
    assert "AI chords" in sheet.ai_document.toPlainText()
    window.close()


def test_sheet_fetch_is_bound_to_original_song_when_selection_changes(
    app, tmp_path, save_ready, monkeypatch
):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa\nhttps://youtu.be/bbbbbbbbbbb")
    first = save_ready(library, "aaaaaaaaaaa", "First")
    second = save_ready(library, "bbbbbbbbbbb", "Second")
    window._completed(first)
    starts = []
    monkeypatch.setattr(window.lyrics_runner, "start", starts.append)
    window.lyrics_url.setText("https://studiomaj7.com/songs/2156/")
    window.load_sheet_button.click()
    assert starts == [["--lyrics-url", "https://studiomaj7.com/songs/2156/"]]
    window._completed(second)
    window._lyrics_loaded({"lyrics": linked_sheet()})
    assert library.ready_result("aaaaaaaaaaa")["lyrics"]["status"] == "linked"
    assert window._current_result["song_id"] == "bbbbbbbbbbb"
    assert window._current_result["lyrics"]["status"] == "imported"
    window._lyrics_finished()
    window.close()


def test_search_buttons_open_song_sites(app, tmp_path, monkeypatch):
    from rhythmokie.ui import main_window

    opened = []
    monkeypatch.setattr(
        main_window.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    window = MainWindow(library_root=tmp_path / "library")
    assert window.lyrics_search_button.text() == "မြန်မာ သီချင်း စာသား/chord ရှာရန်"
    assert window.english_lyrics_search_button.text() == (
        "English သီချင်း စာသား/chord ရှာရန်"
    )
    window.lyrics_search_button.click()
    window.english_lyrics_search_button.click()
    assert opened == ["https://studiomaj7.com", "https://www.chordie.com"]
    window.close()


def test_local_sheet_is_saved_in_user_app_data_and_reloaded(
    app, tmp_path, song, save_ready, monkeypatch
):
    from rhythmokie.ui import main_window

    locations = main_window.QStandardPaths
    original_location = locations.writableLocation
    monkeypatch.setattr(
        locations,
        "writableLocation",
        lambda location: (
            str(tmp_path / "user-data")
            if location == locations.StandardLocation.AppDataLocation
            else original_location(location)
        ),
    )
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    result.pop("song_id")
    window.load_source(song)
    window._completed(dict(result))
    window._import_lyrics(linked_sheet())
    saved = Path(window._current_result["lyrics_override_path"])
    assert saved.is_relative_to(tmp_path / "user-data") and saved.is_file()
    window._completed(dict(result))
    assert window._current_result["lyrics"]["source_url"] == linked_sheet()["source_url"]
    window.close()


def test_processing_percentage_is_numeric_and_visualizer_tracks_playback(
    app, tmp_path, save_ready, monkeypatch
):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    monkeypatch.setattr(window.player, "play", lambda: None)
    window._library_song_selected(result)
    sheet = window.song_window
    assert sheet is not None and sheet.equalizer is not None
    assert sheet.equalizer.isVisible()
    window._queue_activity(True)
    window._status("Removing vocal…")
    window._progress_percent(37.4)
    assert window.progress.maximum() == 100
    assert window.progress.value() == 37
    assert window.progress.text() == "37%"
    assert "37%" in window.status.text()
    window._playback_changed(QMediaPlayer.PlaybackState.PlayingState)
    assert window.equalizer.is_active and sheet.equalizer.is_active
    assert sheet.equalizer.bar_heights()
    window._playback_changed(QMediaPlayer.PlaybackState.PausedState)
    assert not window.equalizer.is_active and not sheet.equalizer.is_active
    window._queue_activity(False)
    window.close()


def test_song_sheet_can_toggle_individual_uvr_stems(app, tmp_path, save_ready):
    window = MainWindow(library_root=tmp_path / "library")
    library = window.library_panel.controller.library
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa")
    result["stems"] = {
        name: result["audio"]
        for name in (
            "vocals",
            "guitar",
            "keys",
            "synthesizer",
            "bass",
            "drums",
            "percussion",
            "orchestra",
            "other",
        )
    }
    window._completed(result)
    window._open_song_window(result)
    sheet = window.song_window
    assert sheet.stem_panel.isVisible()
    assert len(window._stem_players) == 9
    assert not sheet.stem_buttons["vocals"].isChecked()
    sheet.stem_buttons["vocals"].setChecked(True)
    assert window._stem_buttons["vocals"].isChecked()
    assert "Vocals: On" == window._stem_buttons["vocals"].text()
    window._stem_buttons["vocals"].setChecked(False)
    assert not sheet.stem_buttons["vocals"].isChecked()
    assert not window.vocal_button.isEnabled() and not window.rhythm_button.isEnabled()
    window.close()
    app.processEvents()


def test_wifi_stream_and_about_tabs(app, tmp_path, save_ready, monkeypatch):
    import json
    import socket
    import urllib.request

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QLabel

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    settings = QSettings()
    previous_enabled = settings.value("stream/enabled")
    previous_port = settings.value("stream/port")
    settings.remove("stream/enabled")
    settings.setValue("stream/port", port)
    monkeypatch.setenv("RHYTHMOKIE_STREAM_IP", "192.168.1.50")
    window = MainWindow(library_root=tmp_path / "library")
    try:
        titles = [window.source_tabs.tabText(i) for i in range(window.source_tabs.count())]
        assert titles == [
            "YouTube queue & library",
            "Local audio tools",
            "Audio Output",
            "WiFi Stream",
            "Support",
            "About",
        ]
        assert not window.playback_panel.isHidden()
        assert window.playback_panel.parent() is window.library_page
        window.source_tabs.setCurrentIndex(1)
        assert not window.playback_panel.isHidden()
        assert window.playback_panel.parent() is window.local_page
        window.source_tabs.setCurrentIndex(2)
        assert window.playback_panel.isHidden()
        window.source_tabs.setCurrentIndex(3)
        assert window.playback_panel.isHidden()
        window.source_tabs.setCurrentIndex(4)
        assert window.playback_panel.isHidden()
        window.source_tabs.setCurrentIndex(5)
        assert window.playback_panel.isHidden()
        window.source_tabs.setCurrentIndex(0)
        assert not window.playback_panel.isHidden()
        tab = window.stream_tab
        assert tab.enabled.isChecked()
        assert tab.server is not None and tab.server.running
        assert tab.ip_value.text() == "192.168.1.50"
        assert tab.port_value.value() == tab.server.port == port
        assert "HTTP + SSE" in tab.protocol_value.text()
        assert not tab.qr_label.pixmap().isNull()
        assert "ON" in tab.status.text()

        library = window.library_panel.controller.library
        library.enqueue("https://youtu.be/aaaaaaaaaaa")
        result = save_ready(library, "aaaaaaaaaaa")
        window._completed(result)
        window._position_changed(500)
        with urllib.request.urlopen(
            f"http://127.0.0.1:{tab.server.port}/state", timeout=3
        ) as response:
            state = json.loads(response.read())
        assert state["title"] == "Test song"
        assert state["position_ms"] == 500
        assert state["playing"] is False
        assert state["current"]["line"] == "Last lyric line"
        assert state["current"]["chord"] == "Am"
        assert [line["text"] for line in state["lyrics"]["lines"]] == [
            "First lyric line",
            "Last lyric line",
        ]

        assert window.output_status.text().startswith("Output")
        assert window.primary_output.count() >= 1
        assert window.secondary_output.itemText(0) == "Off (single output)"
        assert 0 <= window.primary_output_volume.value() <= 100
        assert 0 <= window.secondary_output_volume.value() <= 100
        about_text = "\n".join(
            label.text() for label in window.about_tab.findChildren(QLabel)
        )
        assert "R O M  D Y N A M I C S  Co.,Ltd" in about_text
        assert "Spleeter 2stems" in about_text and "CUDA" in about_text
        assert "WiFi" in about_text and "QR" in about_text
        assert "Headphone" in about_text and "recording" in about_text
    finally:
        window.close()
        if previous_enabled is None:
            settings.remove("stream/enabled")
        else:
            settings.setValue("stream/enabled", previous_enabled)
        if previous_port is None:
            settings.remove("stream/port")
        else:
            settings.setValue("stream/port", previous_port)
        app.processEvents()


def test_main_window_has_no_page_scroll_and_fits_landscape(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QScrollArea

    monkeypatch.setattr("rhythmokie.support.gpu_ready", lambda *args, **kwargs: False)
    window = MainWindow(library_root=tmp_path / "library")
    window.resize(1280, 720)
    window.show()
    app.processEvents()
    try:
        assert not isinstance(window.centralWidget(), QScrollArea)
        assert window.source_tabs.minimumSizeHint().height() <= 680
        assert window.root_layout.minimumSize().height() <= 760
        for index in range(window.source_tabs.count()):
            window.source_tabs.setCurrentIndex(index)
            app.processEvents()
            page = window.source_tabs.widget(index)
            assert page.minimumSizeHint().height() <= page.height()
        assert len(window.about_tab._cards) == 10
    finally:
        window.close()
        app.processEvents()


def test_audio_output_has_left_right_speaker_beep_buttons(
    app, tmp_path, monkeypatch
):
    from PySide6.QtWidgets import QPushButton

    window = MainWindow(library_root=tmp_path / "library")
    calls = []
    monkeypatch.setattr(
        window.audio_engine,
        "play_test_tone",
        lambda role, channel: calls.append((role, channel)) or True,
    )
    names = (
        "primaryLeftTest",
        "primaryRightTest",
        "secondaryLeftTest",
        "secondaryRightTest",
    )
    for name in names:
        assert window.findChild(QPushButton, name) is not None
    window.primary_output.addItem("Test Output 1", "test1")
    window.secondary_output.addItem("Test Output 2", "test2")
    window.primary_output.setCurrentIndex(window.primary_output.findData("test1"))
    window.secondary_output.setCurrentIndex(window.secondary_output.findData("test2"))
    window._update_output_test_buttons()
    assert window.primary_left_test.isEnabled()
    assert window.secondary_right_test.isEnabled()
    window.primary_left_test.click()
    window.primary_right_test.click()
    window.secondary_left_test.click()
    assert calls == [
        ("primary", "left"),
        ("primary", "right"),
        ("secondary", "left"),
    ]
    assert "Output 2" in window.output_test_status.text()
    window.secondary_output.setCurrentIndex(window.secondary_output.findData(""))
    assert not window.secondary_left_test.isEnabled()
    window.close()
    app.processEvents()


def test_support_tab_has_one_download_button_and_three_progress_bars(app, monkeypatch):
    from rhythmokie.ui.support_tab import SupportTab

    monkeypatch.setattr(
        "rhythmokie.support.status",
        lambda *args, **kwargs: {
            "label": "Ubuntu 26.04",
            "installed": False,
            "ready": False,
            "message": "GPU Support Pack မထည့်ရသေးပါ။",
        },
    )
    tab = SupportTab()
    labels = [label.text() for label in tab.findChildren(type(tab.status_label))]
    assert any("Nvidia card ရှိမှ Download ပြုလုပ်ရန်ဖြစ်ပါသည်။" in text for text in labels)
    buttons = [
        button
        for button in tab.findChildren(type(tab.download_button))
        if button.objectName() == "primary"
    ]
    assert [button.text() for button in buttons] == ["Download GPU Support Pack"]
    assert [bar.value() for bar in (tab.download_bar, tab.models_bar, tab.driver_bar)] == [
        0,
        0,
        0,
    ]
    tab.set_progress("download", 42.5)
    tab.set_progress("models", 100)
    tab.set_progress("driver", 75)
    assert tab.download_bar.value() == 42
    assert tab.download_percent.text() == "42%"
    assert tab.models_percent.text() == "100%"
    assert tab.driver_bar.value() == 75
    tab.deleteLater()
    app.processEvents()


def test_gpu_models_are_disabled_until_support_pack_and_gpu_are_ready(
    app, tmp_path, monkeypatch
):
    monkeypatch.setattr("rhythmokie.support.gpu_ready", lambda *args, **kwargs: False)
    window = MainWindow(library_root=tmp_path / "library")
    assert not window.model.model().item(1).isEnabled()
    assert not window.model.model().item(2).isEnabled()
    window.model.setCurrentIndex(1)
    assert window.model.currentData() == "spleeter-2stems"
    window.close()
    app.processEvents()

    monkeypatch.setattr("rhythmokie.support.gpu_ready", lambda *args, **kwargs: True)
    ready = MainWindow(library_root=tmp_path / "library")
    assert ready.model.model().item(1).isEnabled()
    assert ready.model.model().item(2).isEnabled()
    ready.model.setCurrentIndex(1)
    assert ready.model.currentData() == "xlance-msr"
    assert ready.device.currentData() == "cuda"
    ready.model.setCurrentIndex(2)
    assert ready.model.currentData() == "xlance-msr-vocals"
    ready.close()
    app.processEvents()


def test_library_single_click_plays_and_triple_click_removes_song(app, tmp_path, save_ready):
    from rhythmokie.library import Library
    from rhythmokie.ui.library_panel import LibraryPanel

    root = tmp_path / "library"
    library = Library(root)
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    result = save_ready(library, "aaaaaaaaaaa", "Click Song")
    panel = LibraryPanel(root, lambda: ("spleeter-2stems", "cpu"))
    played, messages = [], []
    panel.song_selected.connect(played.append)
    panel.progress.connect(messages.append)
    try:
        panel._row_clicked(0)
        until(app, lambda: bool(played))
        assert played[0]["title"] == "Click Song"
        folder = Path(result["folder"])
        assert folder.is_dir()

        panel._row_clicked(0)
        panel._row_clicked(0)
        panel._row_clicked(0)
        app.processEvents()
        assert panel.rows == []
        assert not folder.exists()
        assert any("Removed from queue" in message for message in messages)
    finally:
        if panel.controller:
            panel.controller.close()
        panel.deleteLater()
        app.processEvents()


def test_active_library_song_cannot_be_removed(app, tmp_path, save_ready):
    from rhythmokie.library import Library
    from rhythmokie.ui.library_panel import LibraryPanel

    root = tmp_path / "library"
    library = Library(root)
    library.enqueue("https://youtu.be/aaaaaaaaaaa")
    save_ready(library, "aaaaaaaaaaa", "Active Song")
    panel = LibraryPanel(root, lambda: ("spleeter-2stems", "cpu"))
    messages = []
    panel.progress.connect(messages.append)
    try:
        panel.controller.active_id = "aaaaaaaaaaa"
        panel._row_clicked(0)
        panel._row_clicked(0)
        panel._row_clicked(0)
        app.processEvents()
        assert len(panel.rows) == 1
        assert any("Cannot remove song" in message for message in messages)
    finally:
        panel.controller.active_id = None
        panel.controller.close()
        panel.deleteLater()
        app.processEvents()
