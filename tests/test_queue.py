import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from rhythmokie.library import Library
from rhythmokie.ui.queue import QueueController


class FakeRunner(QObject):
    progress = Signal(str)
    progress_percent = Signal(float)
    succeeded = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.busy = False
        self.starts = []

    def start(self, arguments):
        assert not self.busy, "Jobs must never overlap"
        self.busy = True
        self.starts.append(arguments[-1])

    def complete(self, error=None):
        self.busy = False
        if error:
            self.failed.emit(error)
        else:
            self.succeeded.emit({})
        self.finished.emit()

    def cancel(self):
        self.busy = False
        self.cancelled.emit()
        self.finished.emit()


@pytest.fixture
def controller(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("rhythmokie.ui.queue.JobRunner", FakeRunner)
    queue = QueueController(tmp_path)
    queue.add("https://youtu.be/aaaaaaaaaaa\nhttps://youtu.be/bbbbbbbbbbb", "spleeter-2stems", "cpu")
    yield app, queue
    queue.close()
    app.processEvents()


def test_queue_runs_one_at_a_time_and_continues_after_failure(controller):
    app, queue = controller
    queue.start()
    queue.start()
    assert queue.runner.starts == ["aaaaaaaaaaa"]
    queue.runner.complete(error="Download failed")
    app.processEvents()
    assert queue.library.get("aaaaaaaaaaa")["status"] == "failed"
    assert queue.runner.starts == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    queue.library.update("bbbbbbbbbbb", status="ready")
    queue.runner.complete()
    app.processEvents()
    assert not queue.busy


def test_pause_finishes_current_and_resume_starts_next(controller):
    app, queue = controller
    queue.start()
    queue.pause()
    assert queue.busy and not queue.running
    queue.library.update("aaaaaaaaaaa", status="ready")
    queue.runner.complete()
    app.processEvents()
    assert queue.runner.starts == ["aaaaaaaaaaa"] and not queue.busy
    queue.start()
    assert queue.runner.starts == ["aaaaaaaaaaa", "bbbbbbbbbbb"]


def test_cancel_and_retry_are_persisted(controller):
    app, queue = controller
    queue.start()
    queue.pause()
    queue.cancel_current()
    assert queue.library.get("aaaaaaaaaaa")["status"] == "cancelled"
    queue.retry("aaaaaaaaaaa")
    assert Library(queue.library.root).get("aaaaaaaaaaa")["status"] == "queued"
    queue.start()
    assert queue.runner.starts == ["aaaaaaaaaaa", "aaaaaaaaaaa"]


def test_library_lock_prevents_a_second_queue(controller):
    app, queue = controller
    with pytest.raises(RuntimeError, match="already open"):
        QueueController(queue.library.root)


def test_local_job_blocks_queue_start(controller):
    app, queue = controller
    queue.external_busy = True
    queue.start()
    assert not queue.busy and queue.runner.starts == []


def test_clear_songs_is_rejected_while_busy_and_emits_changed(controller):
    app, queue = controller
    changes = []
    queue.changed.connect(lambda: changes.append(True))
    queue.start()
    with pytest.raises(RuntimeError, match="Wait for the current queue job"):
        queue.clear_songs()
    queue.running = False
    queue.cancel_current()
    app.processEvents()
    assert queue.clear_songs() and queue.library.songs() == []
    assert changes
    assert queue.clear_songs() == []


def test_retry_can_change_unavailable_device(controller):
    app, queue = controller
    queue.library.update("aaaaaaaaaaa", status="failed", device="cuda")
    queue.retry("aaaaaaaaaaa", "spleeter-2stems", "cpu")
    song = queue.library.get("aaaaaaaaaaa")
    assert song["device"] == "cpu" and song["status"] == "queued"


def test_queue_forwards_exact_progress_percent(controller):
    app, queue = controller
    percents, task_percents = [], []
    queue.progress_percent.connect(percents.append)
    queue.task_progress_percent.connect(lambda task_id, value: task_percents.append(value))
    queue.start()
    assert percents == [0.0]
    queue.runner.progress_percent.emit(42.5)
    assert percents == [0.0, 42.5]
    queue.runner.complete()
    app.processEvents()
    queue.runner.complete()
    app.processEvents()
    assert not queue.busy
    queue.add_task(["--source", "song.wav"])
    queue.start()
    queue.runner.progress_percent.emit(17.0)
    assert task_percents == [17.0]
