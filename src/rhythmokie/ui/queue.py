from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QLockFile, QObject, QTimer, Signal

from rhythmokie.library import Library
from rhythmokie.ui.jobs import JobRunner


@dataclass
class QueuedTask:
    """A non-library processing job (for example a local audio preparation)."""

    id: str
    kind: str
    label: str
    arguments: list[str]
    status: str = "queued"
    error: str = ""
    result: dict | None = None


class QueueController(QObject):
    """Single sequential queue for downloads, separation and local jobs.

    Library songs are persisted in SQLite, while ad-hoc jobs live for the
    current session. Both kinds share one worker runner so AI models never
    compete for the CPU/GPU and the queue keeps advancing after failures.
    """

    changed = Signal()
    activity_changed = Signal(bool)
    progress = Signal(str)
    progress_percent = Signal(float)
    task_started = Signal(str)
    task_progress = Signal(str, str)
    task_progress_percent = Signal(str, float)
    task_succeeded = Signal(str, dict)
    task_failed = Signal(str, str)
    task_cancelled = Signal(str)

    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.library = Library(root)
        self.lock = QLockFile(str(self.library.root / ".queue.lock"))
        self.lock.setStaleLockTime(0)
        if not self.lock.tryLock(0):
            raise RuntimeError("This library is already open in another Rhythmokie window.")
        self.library.recover()
        self.runner = JobRunner(self)
        self.runner.progress.connect(self._progress)
        if hasattr(self.runner, "progress_percent"):
            self.runner.progress_percent.connect(self._progress_percent)
        self.runner.succeeded.connect(self._succeeded)
        self.runner.failed.connect(self._failed)
        self.runner.cancelled.connect(self._cancelled)
        self.runner.finished.connect(self._finished)
        self.active_percent = 0.0
        self.active_id: str | None = None
        self.active_task: QueuedTask | None = None
        self.tasks: list[QueuedTask] = []
        self.running = False
        self.auto_start = False
        self.external_busy = False
        self.closing = False
        self._paused = False

    @property
    def busy(self) -> bool:
        return self.active_id is not None or self.active_task is not None or self.running

    def pending_tasks(self) -> list[QueuedTask]:
        return [task for task in self.tasks if task.status == "queued"]

    def get_task(self, task_id: str) -> QueuedTask | None:
        return next((task for task in self.tasks if task.id == task_id), None)

    def add(self, text: str, model: str, device: str) -> tuple[int, int]:
        result = self.library.enqueue(text, model, device)
        self.changed.emit()
        if result[0] and self.auto_start and not self._paused:
            self.start()
        return result

    def add_task(
        self, arguments: list[str], *, kind: str = "local", label: str = ""
    ) -> str:
        """Append an ad-hoc worker job to the same sequential queue."""
        if self.closing:
            raise RuntimeError("The queue is closing.")
        task = QueuedTask(
            id=uuid4().hex,
            kind=kind,
            label=label or kind,
            arguments=list(arguments),
        )
        self.tasks.append(task)
        self.changed.emit()
        if self.auto_start and not self._paused and not self.external_busy:
            self.start()
        elif self.running:
            self._advance()
        return task.id

    def cancel_task(self, task_id: str) -> None:
        task = self.get_task(task_id)
        if task is None:
            return
        if self.active_task is task:
            self.cancel_current()
            return
        if task.status == "queued":
            task.status = "cancelled"
            task.error = "Cancelled by user."
            self.task_cancelled.emit(task.id)
            self.changed.emit()

    def start(self) -> None:
        if self.external_busy or self.closing:
            return
        self._paused = False
        self.running = True
        self.activity_changed.emit(self.busy)
        self._advance()

    def pause(self) -> None:
        self.running = False
        self._paused = True
        self.changed.emit()
        self.activity_changed.emit(self.busy)

    def retry(self, song_id: str, model: str | None = None, device: str | None = None) -> None:
        if self.library.get(song_id)["status"] not in ("failed", "cancelled"):
            return
        fields = {"status": "queued", "error": ""}
        if model is not None:
            fields["model"] = model
        if device is not None:
            fields["device"] = device
        self.library.update(song_id, **fields)
        self.changed.emit()
        if self.running and not self.active_id and not self.active_task:
            self._advance()

    def remove_song(self, song_id: str) -> dict:
        if self.active_id == song_id:
            raise RuntimeError(
                "Currently processing song cannot be removed. Cancel current first."
            )
        song = self.library.remove(song_id)
        self.changed.emit()
        return song

    def clear_songs(self) -> list[dict]:
        if self.busy or self.active_id is not None or self.active_task is not None:
            raise RuntimeError(
                "Wait for the current queue job to finish or cancel it before clearing playlists."
            )
        songs = self.library.clear()
        self.changed.emit()
        return songs

    def cancel_current(self) -> None:
        if self.active_id or self.active_task:
            self.runner.cancel()

    def close(self) -> None:
        self.closing = True
        self.pause()
        if self.active_id or self.active_task:
            self.cancel_current()
        else:
            self.lock.unlock()

    def _next_song(self):
        return next((song for song in self.library.songs() if song["status"] == "queued"), None)

    def _advance(self) -> None:
        if (
            not self.running
            or self.active_id
            or self.active_task
            or self.runner.busy
            or self.closing
            or self.external_busy
        ):
            return
        pending = self._next_song()
        if pending is not None:
            self.active_id = pending["id"]
            self.library.update(self.active_id, status="processing", error="")
            self.active_percent = 0.0
            self.changed.emit()
            self.progress_percent.emit(0.0)
            self.activity_changed.emit(True)
            self.runner.start(["--library", str(self.library.root), "--song", self.active_id])
            return
        task = next((item for item in self.tasks if item.status == "queued"), None)
        if task is not None:
            task.status = "processing"
            task.error = ""
            self.active_task = task
            self.active_percent = 0.0
            self.changed.emit()
            self.progress_percent.emit(0.0)
            self.activity_changed.emit(True)
            self.task_started.emit(task.id)
            self.runner.start(list(task.arguments))
            return
        self.running = False
        self.changed.emit()
        self.activity_changed.emit(False)
        self.progress.emit("Queue finished. Ready songs are saved in your library.")

    def _progress(self, message: str) -> None:
        if self.active_task is not None:
            self.task_progress.emit(self.active_task.id, message)
        self.progress.emit(message)
        self.changed.emit()

    def _progress_percent(self, percent: float) -> None:
        self.active_percent = max(0.0, min(100.0, float(percent)))
        if self.active_task is not None:
            self.task_progress_percent.emit(self.active_task.id, self.active_percent)
        self.progress_percent.emit(self.active_percent)

    def _succeeded(self, result: dict) -> None:
        # The worker publishes ready song status and file paths before returning.
        if self.active_task is not None:
            task = self.active_task
            task.status = "ready"
            task.result = result
            self.task_succeeded.emit(task.id, result)
        self.changed.emit()

    def _failed(self, message: str) -> None:
        if self.active_task is not None:
            task = self.active_task
            task.status = "failed"
            task.error = message
            self.task_failed.emit(task.id, message)
            self.progress.emit(f"{task.label} failed; continuing the queue.")
        else:
            if self.active_id:
                self.library.update(self.active_id, status="failed", error=message)
            self.progress.emit("Song failed; details are in the library. Continuing the queue.")
        self.changed.emit()

    def _cancelled(self) -> None:
        if self.active_task is not None:
            task = self.active_task
            task.status = "cancelled"
            task.error = "Cancelled by user."
            self.task_cancelled.emit(task.id)
        elif self.active_id:
            self.library.update(self.active_id, status="cancelled", error="Cancelled by user.")
        self.changed.emit()

    def _finished(self) -> None:
        self.active_id = None
        self.active_task = None
        self.active_percent = 0.0
        self.changed.emit()
        self.activity_changed.emit(self.busy)
        if self.closing:
            self.lock.unlock()
        elif self.running:
            QTimer.singleShot(0, self._advance)
