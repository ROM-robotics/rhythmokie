import json
import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from rhythmokie import support


def worker_command(arguments: list[str]) -> tuple[str, list[str]]:
    if getattr(sys, "frozen", False):
        return sys.executable, ["--worker", *arguments]
    return sys.executable, ["-u", "-m", "rhythmokie.worker", *arguments]


class JobRunner(QObject):
    """Keep Qt responsive and allow cancellation during model loading/inference."""

    progress = Signal(str)
    progress_percent = Signal(float)
    succeeded = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._done)
        self.process.errorOccurred.connect(self._process_error)
        self._settled = True
        self._buffer = bytearray()
        self._stderr = bytearray()
        self._result = None
        self._error = None
        self._cancelled = False
        self._tree_killer = QProcess(self)
        self._tree_killer.finished.connect(self._tree_kill_finished)
        self._tree_killer.errorOccurred.connect(self._tree_kill_error)
        self._tree_killer.setStandardOutputFile(QProcess.nullDevice())
        self._tree_killer.setStandardErrorFile(QProcess.nullDevice())

    @property
    def busy(self) -> bool:
        return not self._settled

    def start(self, arguments: list[str]) -> None:
        if self.busy:
            raise RuntimeError("A job is already running.")
        self._buffer.clear()
        self._stderr.clear()
        self._result = None
        self._error = None
        self._cancelled = False
        self._settled = False
        environment = QProcessEnvironment.systemEnvironment()
        for key, value in support.worker_env_overrides().items():
            environment.insert(key, value)
        self.process.setProcessEnvironment(environment)
        program, args = worker_command(arguments)
        self.process.start(program, args)

    def cancel(self) -> None:
        if not self.busy:
            return
        self._cancelled = True
        pid = self.process.processId()
        # Linux workers create a session so FFmpeg is also stopped on cancellation.
        if sys.platform == "linux" and pid:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                self.process.kill()
        elif sys.platform == "win32" and pid:
            # Stop FFmpeg/yt-dlp descendants as well as the isolated worker.
            taskkill = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/taskkill.exe"
            self._tree_killer.start(str(taskkill), ["/PID", str(pid), "/T", "/F"])
        else:
            self.process.kill()

    def _tree_kill_finished(self, code, status):
        if self.busy and self._cancelled and code != 0:
            self.process.kill()

    def _tree_kill_error(self, error):
        if error == QProcess.ProcessError.FailedToStart and self.busy and self._cancelled:
            self.process.kill()

    def _read_stdout(self) -> None:
        self._buffer.extend(bytes(self.process.readAllStandardOutput()))
        while b"\n" in self._buffer:
            line, _, rest = self._buffer.partition(b"\n")
            self._buffer = bytearray(rest)
            try:
                event = json.loads(line)
                kind = event.get("event")
                if kind == "progress":
                    self.progress.emit(event["message"])
                    value = event.get("percent")
                    if value is not None:
                        try:
                            percent = float(value)
                        except (TypeError, ValueError):
                            percent = None
                        if percent is not None:
                            self.progress_percent.emit(max(0.0, min(100.0, percent)))
                elif kind == "result":
                    self._result = event["result"]
                elif kind == "error":
                    self._error = event["message"]
            except (ValueError, KeyError, AttributeError):
                self._error = "The processing engine returned an invalid response."

    def _read_stderr(self) -> None:
        self._stderr.extend(bytes(self.process.readAllStandardError()))
        self._stderr = self._stderr[-8000:]

    def _process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart and not self._settled:
            self._settled = True
            self.failed.emit(self.process.errorString())
            self.finished.emit()

    def _done(self, code: int, status: QProcess.ExitStatus) -> None:
        if self._settled:
            return
        self._read_stdout()
        self._read_stderr()
        self._settled = True
        if self._cancelled:
            self.cancelled.emit()
        elif code == 0 and status == QProcess.ExitStatus.NormalExit and self._result:
            self.succeeded.emit(self._result)
        else:
            details = self._stderr.decode("utf-8", errors="replace")[-2500:]
            self.failed.emit(self._error or f"Processing stopped unexpectedly.\n{details}")
        self.finished.emit()
