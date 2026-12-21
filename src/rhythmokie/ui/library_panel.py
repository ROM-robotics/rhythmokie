import sqlite3
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSettings, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.ui.queue import QueueController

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
    activity_changed = Signal(bool)
    selection_updated = Signal()

    def __init__(self, root: Path, options: Callable[[], tuple[str, str]], parent=None):
        super().__init__(parent)
        self.options = options
        self.controller: QueueController | None = None
        self.rows = []
        self._external_busy = False
        self._build()
        self.open_library(root)

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 8)
        path_row = QHBoxLayout()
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
        layout.addLayout(path_row)
        content = QHBoxLayout()
        entry = QVBoxLayout()
        hint = QLabel("YouTube links ကို တစ်ကြောင်းတစ်ခု ထည့်ပါ")
        hint.setWordWrap(True)
        entry.addWidget(hint)
        self.urls = QPlainTextEdit()
        self.urls.setPlaceholderText("https://www.youtube.com/watch?v=…\nhttps://youtu.be/…")
        self.urls.setMinimumHeight(80)
        self.urls.setMaximumHeight(120)
        entry.addWidget(self.urls, 1)
        buttons = QGridLayout()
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
        content.addLayout(entry, 2)

        saved = QVBoxLayout()
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Song", "Status", "Details"])
        self.table.setMinimumHeight(150)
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
        self.table.cellDoubleClicked.connect(lambda row, column: self._sing())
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
        ):
            button.setMinimumHeight(38)

    def open_library(self, root: Path) -> bool:
        if self.controller and self.controller.busy:
            return False
        if self.controller and root.expanduser().resolve() == self.controller.library.root:
            return True
        try:
            replacement = QueueController(root, self)
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
            self.progress.emit(str(error))
            self.counts.setText(str(error))
            if self.controller is None:
                self._set_available(False)
            return False
        if self.controller:
            self.controller.close()
            self.controller.deleteLater()
        self.controller = replacement
        replacement.external_busy = self._external_busy
        replacement.changed.connect(self.refresh)
        replacement.progress.connect(self.progress)
        replacement.activity_changed.connect(self._activity)
        self.library_path.setText(str(replacement.library.root))
        self._set_available(True)
        self.refresh()
        return True

    def _set_available(self, available: bool):
        for button in (
            self.add_button,
            self.start_button,
            self.pause_button,
            self.cancel_current,
            self.sing_button,
            self.retry_button,
            self.skip_button,
            self.open_folder,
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
        for row, song in enumerate(self.rows):
            for column, value in enumerate(
                (
                    song["title"],
                    STATUS_LABELS.get(song["status"], song["status"]),
                    song["error"],
                )
            ):
                item = QTableWidgetItem(value)
                item.setToolTip(song["url"] if column == 0 else value)
                self.table.setItem(row, column, item)
            if song["id"] == selected_id:
                self.table.selectRow(row)
        self.table.blockSignals(False)
        ready = sum(song["status"] == "ready" for song in self.rows)
        waiting = sum(song["status"] == "queued" for song in self.rows)
        self.counts.setText(f"{ready} ready · {waiting} queued · {len(self.rows)} total")
        self.browse.setEnabled(not self.controller.busy)
        self.start_button.setEnabled(
            not self._external_busy and not self.controller.running and waiting > 0
        )
        self.pause_button.setEnabled(self.controller.running)
        self.cancel_current.setEnabled(self.controller.active_id is not None)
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

    def _add(self):
        if self.controller is None:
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

    def _activity(self, busy: bool):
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
