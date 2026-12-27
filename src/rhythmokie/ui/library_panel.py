import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSettings, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.ui.queue import QueueController

class SongTable(QTableWidget):
    """Song table that reports every left-button/touch tap on a row."""

    row_clicked = Signal(int)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            index = self.indexAt(event.position().toPoint())
            if index.isValid():
                self.row_clicked.emit(index.row())


STATUS_LABELS = {
    "queued": "Queued",
    "processing": "Starting…",
    "downloading": "Downloading…",
    "separating": "Removing vocal…",
    "analyzing": "Finding chords…",
    "transcribing": "Preparing…",
    "ready": "Ready",
    "failed": "Failed",
    "cancelled": "Cancelled",
}


class LibraryPanel(QWidget):
    song_selected = Signal(dict)
    progress = Signal(str)
    progress_percent = Signal(float)
    activity_changed = Signal(bool)
    selection_updated = Signal()
    task_started = Signal(str)
    task_progress = Signal(str, str)
    task_progress_percent = Signal(str, float)
    task_succeeded = Signal(str, dict)
    task_failed = Signal(str, str)
    task_cancelled = Signal(str)

    def __init__(self, root: Path, options: Callable[[], tuple[str, str]], parent=None):
        super().__init__(parent)
        self.options = options
        self.controller: QueueController | None = None
        self.rows = []
        self._external_busy = False
        self._available = False
        self._active_percent: float | None = None
        self._requested_root = Path(root).expanduser()
        self._locked_error = ""
        self._retry_timer = QTimer(self)
        self._retry_timer.setInterval(1500)
        self._retry_timer.timeout.connect(self._retry_locked_library)
        self._build()
        self.open_library(root)

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 6)
        layout.setSpacing(6)
        path_row = QHBoxLayout()
        path_row.setSpacing(6)
        path_row.addWidget(QLabel("Library"))
        self.library_path = QLineEdit()
        self.library_path.setReadOnly(True)
        path_row.addWidget(self.library_path, 1)
        self.browse = QPushButton("Choose folder…")
        self.browse.clicked.connect(self._browse)
        path_row.addWidget(self.browse)
        self.open_folder = QPushButton("Open folder")
        self.open_folder.clicked.connect(self._open_folder)
        path_row.addWidget(self.open_folder)
        self.backup_button = QPushButton("Data backup")
        self.backup_button.setObjectName("dataBackupButton")
        self.backup_button.setToolTip(
            "Save all songs, lyrics, AI chords and audio as one ZIP backup file"
        )
        self.backup_button.clicked.connect(self._backup)
        path_row.addWidget(self.backup_button)
        self.restore_button = QPushButton("Restore backup")
        self.restore_button.setObjectName("restoreBackupButton")
        self.restore_button.setToolTip("Restore songs from a Rhythmokie ZIP backup file")
        self.restore_button.clicked.connect(self._restore)
        path_row.addWidget(self.restore_button)
        self.clear_playlists_button = QPushButton("Clear playlists")
        self.clear_playlists_button.setObjectName("clearPlaylistsButton")
        self.clear_playlists_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon)
        )
        self.clear_playlists_button.setToolTip(
            "Remove all songs from the YouTube queue & library"
        )
        self.clear_playlists_button.setAccessibleName("Clear playlists")
        self.clear_playlists_button.clicked.connect(self._clear_playlists)
        path_row.addWidget(self.clear_playlists_button)
        layout.addLayout(path_row)
        content = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        content.setSpacing(10)
        self.content_layout = content
        entry = QVBoxLayout()
        entry.setSpacing(4)
        hint = QLabel("YouTube links ကို တစ်ကြောင်းတစ်ခု ထည့်ပါ")
        hint.setWordWrap(True)
        entry.addWidget(hint)
        self.urls = QPlainTextEdit()
        self.urls.setPlaceholderText("https://www.youtube.com/watch?v=…\nhttps://youtu.be/…")
        self.urls.setMinimumHeight(48)
        self.urls.setMaximumHeight(64)
        entry.addWidget(self.urls)
        buttons = QGridLayout()
        buttons.setHorizontalSpacing(6)
        buttons.setVerticalSpacing(4)
        self.add_button = QPushButton("Add to queue")
        self.add_button.clicked.connect(self._add)
        self.start_button = QPushButton("Start / Resume")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(self._start)
        self.pause_button = QPushButton("Pause after current")
        self.pause_button.clicked.connect(self._pause)
        self.cancel_current = QPushButton("Cancel current")
        self.cancel_current.clicked.connect(self._cancel)
        buttons.addWidget(self.add_button, 0, 0)
        buttons.addWidget(self.start_button, 0, 1)
        buttons.addWidget(self.pause_button, 1, 0)
        buttons.addWidget(self.cancel_current, 1, 1)
        entry.addLayout(buttons)
        self.counts = QLabel("No songs yet")
        self.counts.setWordWrap(True)
        entry.addWidget(self.counts)
        entry.addStretch(1)
        content.addLayout(entry, 2)

        saved = QVBoxLayout()
        saved.setSpacing(4)
        self.table = SongTable(0, 3)
        self.table.setHorizontalHeaderLabels(["Song", "Status", "Details"])
        self.table.setMinimumHeight(90)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(300)
        self._click_timer.timeout.connect(self._click_timeout)
        self._click_song_id: str | None = None
        self._click_count = 0
        self.table.row_clicked.connect(self._row_clicked)
        saved.addWidget(self.table, 1)
        song_actions = QHBoxLayout()
        self.sing_button = QPushButton("ရွေးဆိုမယ် / Sing selected")
        self.sing_button.setObjectName("primary")
        self.sing_button.clicked.connect(self._sing)
        # The main window places this control alongside Vocal and Rhythm toggles.
        self.retry_button = QPushButton("Retry selected")
        self.retry_button.clicked.connect(self._retry)
        song_actions.addWidget(self.retry_button)
        self.skip_button = QPushButton("Skip queued")
        self.skip_button.clicked.connect(self._skip)
        song_actions.addWidget(self.skip_button)
        saved.addLayout(song_actions)
        content.addLayout(saved, 3)
        layout.addLayout(content)
        for button in (
            self.browse,
            self.open_folder,
            self.add_button,
            self.start_button,
            self.pause_button,
            self.cancel_current,
            self.retry_button,
            self.skip_button,
            self.backup_button,
            self.restore_button,
            self.clear_playlists_button,
        ):
            button.setMinimumHeight(30)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "content_layout"):
            direction = (
                QBoxLayout.Direction.TopToBottom
                if self.width() < 850
                else QBoxLayout.Direction.LeftToRight
            )
            if self.content_layout.direction() != direction:
                self.content_layout.setDirection(direction)

    def _retry_locked_library(self) -> None:
        if self.controller is not None or not self._requested_root:
            self._retry_timer.stop()
            return
        self.open_library(self._requested_root)

    def open_library(self, root: Path) -> bool:
        if self.controller and self.controller.busy:
            return False
        requested = Path(root).expanduser()
        if self.controller and requested.resolve() == self.controller.library.root:
            return True
        try:
            replacement = QueueController(requested, self)
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
            message = str(error)
            self._requested_root = requested
            self.counts.setText(f"Library not available: {message}")
            if message != self._locked_error:
                self._locked_error = message
                self.progress.emit(message)
            if self.controller is None:
                self._set_available(False)
            if not self._retry_timer.isActive():
                self._retry_timer.start()
            return False
        self._locked_error = ""
        self._retry_timer.stop()
        self._requested_root = replacement.library.root
        if self.controller:
            self.controller.close()
            self.controller.deleteLater()
        self.controller = replacement
        replacement.external_busy = self._external_busy
        replacement.auto_start = True
        replacement.changed.connect(self.refresh)
        replacement.progress.connect(self.progress)
        if hasattr(replacement, "progress_percent"):
            replacement.progress_percent.connect(self._progress_percent)
        if hasattr(replacement, "task_progress_percent"):
            replacement.task_progress_percent.connect(self.task_progress_percent)
        replacement.activity_changed.connect(self._activity)
        replacement.task_started.connect(self.task_started)
        replacement.task_progress.connect(self.task_progress)
        replacement.task_succeeded.connect(self.task_succeeded)
        replacement.task_failed.connect(self.task_failed)
        replacement.task_cancelled.connect(self.task_cancelled)
        self.library_path.setText(str(replacement.library.root))
        self._set_available(True)
        self.refresh()
        return True

    def _set_available(self, available: bool):
        self._available = available
        self.urls.setEnabled(available)
        for button in (
            self.add_button,
            self.start_button,
            self.pause_button,
            self.cancel_current,
            self.sing_button,
            self.retry_button,
            self.skip_button,
            self.open_folder,
            self.backup_button,
            self.restore_button,
            self.clear_playlists_button,
        ):
            button.setEnabled(available)

    def refresh(self):
        if self.controller is None:
            return
        selected = self.selected()
        selected_id = selected["id"] if selected else None
        self.rows = self.controller.library.songs()
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows))
        active_id = self.controller.active_id
        for row, song in enumerate(self.rows):
            status = STATUS_LABELS.get(song["status"], song["status"])
            if (
                song["id"] == active_id
                and self._active_percent is not None
                and song["status"]
                in ("processing", "downloading", "separating", "analyzing", "transcribing")
            ):
                status = f"{status} {self._active_percent:.0f}%"
            for column, value in enumerate((song["title"], status, song["error"])):
                item = QTableWidgetItem(value)
                item.setToolTip(song["url"] if column == 0 else value)
                self.table.setItem(row, column, item)
            if song["id"] == selected_id:
                self.table.selectRow(row)
        self.table.blockSignals(False)
        ready = sum(song["status"] == "ready" for song in self.rows)
        waiting = sum(song["status"] == "queued" for song in self.rows)
        pending_local = len(self.controller.pending_tasks())
        counts = f"{ready} ready · {waiting} queued · {len(self.rows)} total"
        if pending_local:
            counts += f" · {pending_local} local queued"
        self.counts.setText(counts)
        idle = not self.controller.busy and not self._external_busy
        self.backup_button.setEnabled(self._available and idle)
        self.restore_button.setEnabled(self._available and idle)
        self.clear_playlists_button.setEnabled(
            self._available and idle and bool(self.rows)
        )
        self.browse.setEnabled(not self.controller.busy)
        self.start_button.setEnabled(
            not self._external_busy
            and not self.controller.running
            and (waiting > 0 or pending_local > 0)
        )
        self.pause_button.setEnabled(self.controller.running)
        self.cancel_current.setEnabled(
            self.controller.active_id is not None or self.controller.active_task is not None
        )
        self._selection_changed()

    def selected(self) -> dict | None:
        row = self.table.currentRow()
        return self.rows[row] if 0 <= row < len(self.rows) else None

    def _selection_changed(self):
        song = self.selected()
        self.sing_button.setEnabled(bool(song and song["status"] == "ready"))
        self.retry_button.setEnabled(bool(song and song["status"] in ("failed", "cancelled")))
        self.skip_button.setEnabled(bool(song and song["status"] == "queued"))
        self.selection_updated.emit()

    def queue_task(
        self, arguments: list[str], *, kind: str = "local", label: str = ""
    ) -> str | None:
        """Put a worker job on the shared queue and start it if idle."""
        if self.controller is None:
            return None
        task_id = self.controller.add_task(arguments, kind=kind, label=label)
        if not self.controller.running and not self.controller.external_busy:
            self.controller.start()
        return task_id

    def _add(self):
        if self.controller is None:
            QMessageBox.warning(
                self,
                "Library not available",
                self._locked_error or "The library is not open.",
            )
            return
        try:
            added, skipped = self.controller.add(self.urls.toPlainText(), *self.options())
        except ValueError as error:
            QMessageBox.warning(self, "YouTube links", str(error))
            return
        self.urls.clear()
        self.progress.emit(f"Added {added} songs; skipped {skipped} duplicate links.")

    def _start(self):
        if self.controller:
            self.controller.start()
            self.refresh()

    def _pause(self):
        if self.controller:
            self.controller.pause()
            self.progress.emit(
                "Queue paused. The current song will finish; waiting songs are saved."
            )

    def _cancel(self):
        if self.controller:
            self.controller.cancel_current()

    def _retry(self):
        song = self.selected()
        if self.controller and song:
            self.controller.retry(song["id"], *self.options())

    def _skip(self):
        song = self.selected()
        if self.controller and song and song["status"] == "queued":
            self.controller.library.update(song["id"], status="cancelled", error="Skipped by user.")
            self.refresh()

    def _sing(self):
        song = self.selected()
        if not self.controller or not song or song["status"] != "ready":
            return
        try:
            result = self.controller.library.ready_result(song["id"])
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.controller.library.update(song["id"], status="failed", error=str(error))
            self.refresh()
            self.progress.emit(str(error))
            return
        self.song_selected.emit(result)

    def _row_clicked(self, row: int) -> None:
        if not 0 <= row < len(self.rows):
            return
        song_id = self.rows[row]["id"]
        if song_id != self._click_song_id:
            self._click_timer.stop()
            self._click_song_id = song_id
            self._click_count = 0
        self._click_count += 1
        if self._click_count >= 3:
            self._click_timer.stop()
            self._click_song_id = None
            self._click_count = 0
            self._remove_song(song_id)
            return
        self._click_timer.start()

    def _click_timeout(self) -> None:
        song_id = self._click_song_id
        count = self._click_count
        self._click_song_id = None
        self._click_count = 0
        if not song_id or count not in (1, 2):
            return
        for row, song in enumerate(self.rows):
            if song["id"] == song_id:
                self.table.selectRow(row)
                self._sing()
                return

    def _remove_song(self, song_id: str) -> bool:
        if self.controller is None:
            return False
        try:
            song = self.controller.remove_song(song_id)
        except (RuntimeError, ValueError, sqlite3.Error) as error:
            self.progress.emit(f"Cannot remove song: {error}")
            return False
        self.progress.emit(f"Removed from queue: {song['title']}")
        self.refresh()
        return True

    def _clear_playlists(self) -> bool:
        if self.controller is None or not self.rows:
            self.progress.emit("No songs to clear from the YouTube queue & library.")
            return False
        if self.controller.busy or self._external_busy:
            self.progress.emit(
                "Wait for the current queue job to finish or cancel it before clearing playlists."
            )
            return False
        count = len(self.rows)
        answer = QMessageBox.question(
            self,
            "Clear playlists",
            f"Remove all {count} song(s) from the YouTube queue & library?\n\n"
            "This also deletes their audio, stems, lyrics and chords from this library.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        try:
            removed = self.controller.clear_songs()
        except (RuntimeError, ValueError, sqlite3.Error, OSError) as error:
            self.progress.emit(f"Cannot clear playlists: {error}")
            return False
        self.progress.emit(
            f"Cleared {len(removed)} song(s) from the YouTube queue & library."
        )
        self.refresh()
        return True

    def _progress_percent(self, percent: float):
        self._active_percent = max(0.0, min(100.0, float(percent)))
        if self.controller and self.controller.active_id:
            for row, song in enumerate(self.rows):
                if song["id"] != self.controller.active_id:
                    continue
                item = self.table.item(row, 1)
                if item is not None:
                    label = STATUS_LABELS.get(song["status"], song["status"])
                    item.setText(f"{label} {self._active_percent:.0f}%")
                break
        self.progress_percent.emit(self._active_percent)

    def _activity(self, busy: bool):
        if not busy:
            self._active_percent = None
        self.refresh()
        self.activity_changed.emit(busy)

    def set_external_busy(self, busy: bool):
        self._external_busy = busy
        if self.controller:
            self.controller.external_busy = busy
            self.refresh()

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Choose library folder", self.library_path.text()
        )
        if folder and self.open_library(Path(folder)):
            QSettings().setValue("library/root", str(self.controller.library.root))

    def _open_folder(self):
        if self.controller:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.controller.library.root)))

    def _backup(self):
        if self.controller is None:
            return
        if self.controller.busy or self._external_busy:
            self.progress.emit("Wait for the current queue job to finish before backing up.")
            return
        default_name = (
            f"Rhythmokie-backup-{datetime.now().strftime('%Y%m%d-%H%M')}.zip"
        )
        default_path = self.controller.library.root.parent / default_name
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save data backup",
            str(default_path),
            "ZIP archive (*.zip)",
        )
        if not filename:
            return
        try:
            saved = self.controller.library.export_backup(Path(filename))
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
            self.progress.emit(f"Cannot save backup: {error}")
            return
        self.progress.emit(
            f"Backup saved: {saved} ({len(self.controller.library.songs())} songs)"
        )

    def _restore(self):
        if self.controller is None:
            return
        if self.controller.busy or self._external_busy:
            self.progress.emit("Wait for the current queue job to finish before restoring.")
            return
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Restore data backup",
            str(self.controller.library.root.parent),
            "ZIP archive (*.zip)",
        )
        if not filename:
            return
        try:
            restored = self.controller.library.restore_backup(Path(filename))
        except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile) as error:
            self.progress.emit(f"Cannot restore backup: {error}")
            return
        self.controller.changed.emit()
        self.progress.emit(f"Restored {len(restored)} songs from backup.")
