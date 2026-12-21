import sys
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QProcess, QTimer
from PySide6.QtWidgets import QApplication

from rhythmokie.engine.pipeline import run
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


def test_window_file_result_and_chord_state(app, song, tmp_path):
    window = MainWindow(library_root=tmp_path / "library")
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
    assert window.track.count() == 2 and window.table.rowCount() == 1
    assert "C Major" in window.summary.text()
    assert window.folder_button.isEnabled()
    window.load_source(song)
    assert window.track.count() == 1 and window.table.rowCount() == 0
    assert not window.folder_button.isEnabled()
    window.close()
    app.processEvents()


def test_qt_worker_success(app, song, tmp_path, fake_separator):
    cache, output = tmp_path / "cache", tmp_path / "out"
    run(song, output, cache, "rhythm")
    runner = JobRunner()
    results, errors = [], []
    runner.succeeded.connect(results.append)
    runner.failed.connect(errors.append)
    runner.start(
        [
            "--source",
            str(song),
            "--output",
            str(output),
            "--cache",
            str(cache),
            "--action",
            "no_vocals",
        ]
    )
    assert runner.busy
    until(app, lambda: not runner.busy)
    assert not errors
    assert Path(results[0]["audio"]).is_file()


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
    assert window.table.rowCount() == 2 and window.current_chord.text() == "C"
    window._position_changed(750)
    assert window.current_chord.text() == "Am"
    window._queue_activity(True)
    window.library_panel.table.selectRow(1)
    window.library_panel.sing_button.click()
    assert "Second song" in window.track.currentText() and window.track.count() == 1
    assert window._queue_busy and window.progress.maximum() == 0
    window._queue_activity(False)
    window.close()
    app.processEvents()
    reopened = MainWindow(library_root=root)
    assert len(reopened.library_panel.rows) == 2
    assert all(song["status"] == "ready" for song in reopened.library_panel.rows)
    reopened.close()
