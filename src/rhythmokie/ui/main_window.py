from bisect import bisect_right
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.ui.jobs import JobRunner
from rhythmokie.ui.library_panel import LibraryPanel

STYLE = """
QWidget { background: #111620; color: #e8ecf5; font-size: 14px; }
QMainWindow { background: #111620; }
QLabel#title { font-size: 30px; font-weight: 700; color: #9af1d7; }
QLabel#muted { color: #a6b1c4; }
QFrame#panel { background: #1a2230; border-radius: 12px; }
QFrame#panel QLabel { background: transparent; }
QPushButton { background: #29374b; border: 1px solid #3b4b62;
              border-radius: 7px; padding: 10px 16px; }
QPushButton:hover { background: #354961; }
QPushButton:disabled { color: #657187; background: #1c2431; border-color: #293143; }
QPushButton#primary { background: #73dfbb; color: #10251f; font-weight: 700; }
QPushButton#primary:hover { background: #a2f0d6; }
QPushButton#primary:disabled { background: #29483f; color: #7a968d; }
QLineEdit, QComboBox { background: #1a2230; border: 1px solid #364359;
                       border-radius: 6px; padding: 8px; }
QTableWidget { background: #17202d; alternate-background-color: #1d2939;
               border: 1px solid #364359; gridline-color: #29374b; }
QHeaderView::section { background: #29374b; color: #d8e3f0; border: 0; padding: 9px; }
QTableWidget::item:selected { background: #335a58; color: #c3ffee; }
QProgressBar { border: 1px solid #364359; border-radius: 5px; text-align: center; }
QProgressBar::chunk { background: #73dfbb; }
QSlider::groove:horizontal { height: 6px; background: #364359; border-radius: 3px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; background: #73dfbb;
                            border-radius: 7px; }
"""

LABELS = {
    "no_vocals": "Instrumental · Vocal removed",
    "rhythm": "Rhythm · Drums + bass",
    "no_rhythm": "No rhythm · Vocals + other",
    "analyze": "Instrumental · Chord analysis",
}


def clock_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class MainWindow(QMainWindow):
    def __init__(self, library_root: Path | None = None):
        super().__init__()
        self.setWindowTitle("Rhythmokie — Vocal & Rhythm Studio")
        self.resize(1180, 980)
        self.setMinimumSize(1000, 900)
        self.setStyleSheet(STYLE)
        self.source: Path | None = None
        self.last_folder: Path | None = None
        self.chords: list[dict] = []
        self._close_pending = False
        self._queue_busy = False
        default_library = (
            Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation))
            / "Rhythmokie"
            / "library"
        )
        self._library_root = library_root or Path(
            QSettings().value("library/root", str(default_library))
        )
        self.runner = JobRunner(self)
        self.runner.progress.connect(self._status)
        self.runner.succeeded.connect(self._completed)
        self.runner.failed.connect(self._failed)
        self.runner.cancelled.connect(lambda: self._status("Cancelled. You can start another job."))
        self.runner.finished.connect(self._job_finished)
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.8)
        self.player.setAudioOutput(self.audio_output)
        self.player.positionChanged.connect(self._position_changed)
        self.player.durationChanged.connect(self._duration_changed)
        self.player.playbackStateChanged.connect(self._playback_changed)
        self.player.errorOccurred.connect(self._playback_error)
        self._build_ui()
        self._set_busy(False)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("Rhythmokie")
        title.setObjectName("title")
        layout.addWidget(title)
        subtitle = QLabel("Vocal ဖျောက်ပါ · Rhythm ခွဲထုတ်ပါ · Chords နဲ့ လေ့ကျင့်ပါ")
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)

        self.source_tabs = QTabWidget()
        local = QWidget()
        local_layout = QVBoxLayout(local)
        local_layout.setContentsMargins(8, 12, 8, 8)

        file_row = QHBoxLayout()
        self.file_label = QLabel("သီချင်းတစ်ပုဒ် ရွေးပြီး စတင်ပါ / Choose an audio file")
        self.file_label.setTextFormat(Qt.TextFormat.PlainText)
        self.file_label.setWordWrap(True)
        file_row.addWidget(self.file_label, 1)
        self.open_button = QPushButton("Open song…")
        self.open_button.clicked.connect(self._open)
        file_row.addWidget(self.open_button)
        local_layout.addLayout(file_row)

        settings = QGridLayout()
        self.output_path = QLineEdit(
            str(
                Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation))
                / "Rhythmokie"
            )
        )
        self.browse_output = QPushButton("Browse…")
        self.browse_output.clicked.connect(self._choose_output)
        settings.addWidget(QLabel("Export folder"), 0, 0)
        settings.addWidget(self.output_path, 0, 1, 1, 3)
        settings.addWidget(self.browse_output, 0, 4)
        self.model = QComboBox()
        self.model.addItem("Standard · htdemucs", "htdemucs")
        self.model.addItem("Fine-tuned · htdemucs_ft (slower)", "htdemucs_ft")
        self.device = QComboBox()
        for text, value in (("Auto", "auto"), ("CPU", "cpu"), ("NVIDIA CUDA", "cuda")):
            self.device.addItem(text, value)
        settings.setColumnStretch(1, 1)
        local_layout.addLayout(settings)

        options = QHBoxLayout()
        options.addWidget(QLabel("Model"))
        options.addWidget(self.model, 1)
        options.addWidget(QLabel("Device"))
        options.addWidget(self.device)
        layout.addLayout(options)

        panel = QFrame()
        panel.setObjectName("panel")
        actions = QGridLayout(panel)
        actions.setContentsMargins(16, 16, 16, 16)
        self.action_buttons = []
        for row, column, label, action in (
            (0, 0, "Vocal ဖျောက်မယ် / Remove vocal", "no_vocals"),
            (0, 1, "Rhythm ခွဲထုတ်မယ် / Extract rhythm", "rhythm"),
            (1, 0, "Chords · Key · BPM ပြမယ်", "analyze"),
            (1, 1, "Rhythm ဖျောက်မယ် / Remove rhythm", "no_rhythm"),
        ):
            button = QPushButton(label)
            button.setMinimumHeight(48)
            if action == "no_vocals":
                button.setObjectName("primary")
            button.clicked.connect(lambda checked=False, a=action: self._start(a))
            actions.addWidget(button, row, column)
            self.action_buttons.append(button)
        note = QLabel(
            "Rhythm = drums + bass. No rhythm = vocals + other instruments.\n"
            "First use downloads the model; later jobs reuse the separated stems."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        actions.addWidget(note, 2, 0, 1, 2)
        local_layout.addWidget(panel)
        self.library_panel = LibraryPanel(
            self._library_root,
            lambda: (self.model.currentData(), self.device.currentData()),
            self,
        )
        self.library_panel.song_selected.connect(self._library_song_selected)
        self.library_panel.progress.connect(self._status)
        self.library_panel.activity_changed.connect(self._queue_activity)
        self.source_tabs.addTab(self.library_panel, "YouTube queue & library")
        self.source_tabs.addTab(local, "Local audio tools")
        layout.addWidget(self.source_tabs)

        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        progress_row.addWidget(self.progress, 1)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel_active)
        progress_row.addWidget(self.cancel_button)
        layout.addLayout(progress_row)
        self.status = QLabel("Ready · Audio stays on this computer.")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)

        playback_row = QHBoxLayout()
        self.track = QComboBox()
        self.track.currentIndexChanged.connect(self._select_track)
        playback_row.addWidget(self.track, 1)
        self.play_button = QPushButton("Play")
        self.play_button.clicked.connect(self._toggle_play)
        playback_row.addWidget(self.play_button)
        self.folder_button = QPushButton("Open exports")
        self.folder_button.clicked.connect(self._open_folder)
        playback_row.addWidget(self.folder_button)
        layout.addLayout(playback_row)
        seek_row = QHBoxLayout()
        self.time = QLabel("00:00 / 00:00")
        seek_row.addWidget(self.time)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.sliderReleased.connect(lambda: self.player.setPosition(self.seek.value()))
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(QLabel("Volume"))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.setMaximumWidth(120)
        self.volume.valueChanged.connect(lambda value: self.audio_output.setVolume(value / 100))
        seek_row.addWidget(self.volume)
        layout.addLayout(seek_row)

        self.summary = QLabel("Key: —     BPM: —     Chords: —")
        layout.addWidget(self.summary)
        self.current_chord = QLabel("—")
        self.current_chord.setObjectName("currentChord")
        self.current_chord.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.current_chord.setStyleSheet("font-size: 44px; font-weight: 700; color: #9af1d7;")
        layout.addWidget(self.current_chord)
        self.table = QTableWidget(0, 4)
        self.table.setMinimumHeight(120)
        self.table.setHorizontalHeaderLabels(["Start", "End", "Chord", "Template match"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.cellDoubleClicked.connect(self._seek_chord)
        layout.addWidget(self.table, 1)
        help_label = QLabel(
            "Chords/key/BPM are estimates. Major/minor triads only; N = no clear chord. "
            "Double-click a chord to seek."
        )
        help_label.setObjectName("muted")
        help_label.setWordWrap(True)
        layout.addWidget(help_label)

    def load_source(self, path: Path) -> None:
        if self.runner.busy or self._queue_busy:
            return
        self.player.stop()
        self.source = path.resolve()
        self.file_label.setText(self.source.name)
        self.file_label.setToolTip(str(self.source))
        self.track.clear()
        self.track.addItem("Original", str(self.source))
        self.chords = []
        self.current_chord.setText("—")
        self.table.setRowCount(0)
        self.summary.setText("Key: —     BPM: —     Chords: —")
        self.last_folder = None
        self.progress.setValue(0)
        self._status("Ready. Choose an action.")
        self._set_busy(False)

    def _open(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Choose a song",
            "",
            "Audio (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.aiff *.opus *.wma);;All files (*)",
        )
        if filename:
            self.load_source(Path(filename))

    def _choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export folder", self.output_path.text())
        if folder:
            self.output_path.setText(folder)

    def _set_busy(self, busy: bool) -> None:
        self.library_panel.set_external_busy(busy)
        busy = busy or self._queue_busy
        for widget in (
            self.open_button,
            self.browse_output,
            self.output_path,
            self.model,
            self.device,
        ):
            widget.setEnabled(not busy)
        for button in self.action_buttons:
            button.setEnabled(not busy and self.source is not None)
        self.cancel_button.setEnabled(busy)
        self.play_button.setEnabled(self.track.count() > 0)
        self.folder_button.setEnabled(self.last_folder is not None)
        self.progress.setRange(0, 0 if busy else 100)

    def _start(self, action: str) -> None:
        if self.source is None or self.runner.busy or self._queue_busy:
            return
        if not self.output_path.text().strip():
            QMessageBox.warning(self, "Export folder", "Choose an export folder first.")
            return
        cache = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
        self._set_busy(True)
        self._status("Starting audio engine…")
        self.runner.start(
            [
                "--source",
                str(self.source),
                "--output",
                str(Path(self.output_path.text()).expanduser()),
                "--cache",
                str(Path(cache) / "stems"),
                "--action",
                action,
                "--model",
                self.model.currentData(),
                "--device",
                self.device.currentData(),
            ]
        )

    def _status(self, message: str) -> None:
        self.status.setText(message)

    def _completed(self, result: dict) -> None:
        self.last_folder = Path(result["folder"])
        label = LABELS[result["action"]]
        if "title" in result:
            label = f"{result['title']} · Instrumental"
        self.track.addItem(label, result["audio"])
        self.track.setCurrentIndex(self.track.count() - 1)
        if "analysis" in result:
            analysis = result["analysis"]
            self.chords = analysis["chords"]
            self.current_chord.setText(self.chords[0]["label"] if self.chords else "—")
            tempo = f"{analysis['bpm']:.1f}" if analysis["bpm"] else "Unknown"
            self.summary.setText(
                f"Estimated key: {analysis['key']}     BPM: {tempo}     "
                f"Chord segments: {len(self.chords)}"
            )
            self.table.setRowCount(len(self.chords))
            for row, chord in enumerate(self.chords):
                for column, value in enumerate(
                    (
                        f"{chord['start']:.2f}s",
                        f"{chord['end']:.2f}s",
                        chord["label"],
                        f"{chord['confidence']:.0%}" if chord["label"] != "N" else "—",
                    )
                ):
                    self.table.setItem(row, column, QTableWidgetItem(value))
        self.progress.setValue(100)
        self._status(f"Done · Exported to {self.last_folder}")

    def _failed(self, message: str) -> None:
        self._status("Processing failed. Check the details and try again.")
        box = QMessageBox(QMessageBox.Icon.Warning, "Processing failed", "Audio processing failed.")
        box.setInformativeText(message)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.exec()

    def _job_finished(self) -> None:
        self._set_busy(False)
        if self._close_pending and not self._queue_busy:
            self.close()

    def _queue_activity(self, busy: bool) -> None:
        self._queue_busy = busy
        self._set_busy(self.runner.busy)
        if self._close_pending and not busy and not self.runner.busy:
            self.close()

    def _cancel_active(self) -> None:
        controller = self.library_panel.controller
        if controller and controller.active_id:
            controller.cancel_current()
        else:
            self.runner.cancel()

    def _library_song_selected(self, result: dict) -> None:
        self.player.stop()
        self.chords = []
        self.track.clear()
        self.source = None
        self.table.setRowCount(0)
        self._completed(result)
        self._set_busy(self.runner.busy)
        self._status(f"Ready to sing · {result['title']}")
        self.player.play()

    def _select_track(self, index: int) -> None:
        self.player.stop()
        path = self.track.itemData(index)
        self.player.setSource(QUrl.fromLocalFile(path) if path else QUrl())

    def _toggle_play(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _playback_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        self.play_button.setText(
            "Pause" if state == QMediaPlayer.PlaybackState.PlayingState else "Play"
        )

    def _duration_changed(self, milliseconds: int) -> None:
        self.seek.setRange(0, milliseconds)
        self._position_changed(self.player.position())

    def _position_changed(self, milliseconds: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(milliseconds)
        self.time.setText(
            f"{clock_time(milliseconds / 1000)} / {clock_time(self.player.duration() / 1000)}"
        )
        if self.chords:
            row = bisect_right([chord["start"] for chord in self.chords], milliseconds / 1000) - 1
            if row >= 0 and self.table.currentRow() != row:
                self.table.selectRow(row)
            if row >= 0:
                self.current_chord.setText(self.chords[row]["label"])

    def _seek_chord(self, row: int, column: int) -> None:
        if 0 <= row < len(self.chords):
            self.player.setPosition(int(self.chords[row]["start"] * 1000))

    def _playback_error(self, error, message: str) -> None:
        self._status(f"Playback unavailable: {message}")

    def _open_folder(self) -> None:
        if self.last_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_folder)))

    def closeEvent(self, event) -> None:
        controller = self.library_panel.controller
        if self.runner.busy or (controller and controller.busy):
            self._close_pending = True
            if controller:
                controller.close()
            self.runner.cancel()
            event.ignore()
        else:
            self._close_pending = False
            if controller:
                controller.close()
            self.player.stop()
            event.accept()
