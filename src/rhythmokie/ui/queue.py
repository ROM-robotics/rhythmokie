from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, QTimer, Signal

from rhythmokie.library import Library
from rhythmokie.ui.jobs import JobRunner


class QueueController(QObject):
    changed = Signal()
    activity_changed = Signal(bool)
    progress = Signal(str)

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
        self.runner.succeeded.connect(self._succeeded)
        self.runner.failed.connect(self._failed)
        self.runner.cancelled.connect(self._cancelled)
        self.runner.finished.connect(self._finished)
        self.active_id: str | None = None
        self.running = False
        self.external_busy = False
        self.closing = False

    @property
    def busy(self) -> bool:
        return self.active_id is not None or self.running

    def add(self, text: str, model: str, device: str) -> tuple[int, int]:
        result = self.library.enqueue(text, model, device)
        self.changed.emit()
        return result

    def start(self) -> None:
        if self.external_busy or self.closing:
            return
        self.running = True
        self.activity_changed.emit(self.busy)
        self._advance()

    def pause(self) -> None:
        self.running = False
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
        if self.running and not self.active_id:
            self._advance()

    def cancel_current(self) -> None:
        if self.active_id:
            self.runner.cancel()

    def close(self) -> None:
        self.closing = True
        self.pause()
        if self.active_id:
            self.cancel_current()
        else:
            self.lock.unlock()

    def _advance(self) -> None:
        if not self.running or self.active_id or self.runner.busy or self.closing:
            return
        pending = next((song for song in self.library.songs() if song["status"] == "queued"), None)
        if pending is None:
            self.running = False
            self.changed.emit()
            self.activity_changed.emit(False)
            self.progress.emit("Queue finished. Ready songs are saved in your library.")
            return
        self.active_id = pending["id"]
        self.library.update(self.active_id, status="processing", error="")
        self.changed.emit()
        self.activity_changed.emit(True)
        self.runner.start(["--library", str(self.library.root), "--song", self.active_id])

    def _progress(self, message: str) -> None:
        self.progress.emit(message)
        self.changed.emit()

    def _succeeded(self, result: dict) -> None:
        # The worker publishes ready status and file paths before returning its result.
        self.changed.emit()

    def _failed(self, message: str) -> None:
        if self.active_id:
            self.library.update(self.active_id, status="failed", error=message)
        self.progress.emit("Song failed; details are in the library. Continuing the queue.")
        self.changed.emit()

    def _cancelled(self) -> None:
        if self.active_id:
            self.library.update(self.active_id, status="cancelled", error="Cancelled by user.")
        self.changed.emit()

    def _finished(self) -> None:
        self.active_id = None
        self.changed.emit()
        self.activity_changed.emit(self.busy)
        if self.closing:
            self.lock.unlock()
        elif self.running:
            QTimer.singleShot(0, self._advance)
