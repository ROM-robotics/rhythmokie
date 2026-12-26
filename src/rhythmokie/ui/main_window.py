import hashlib
import json
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.engine.lyrics import empty_lyrics
from rhythmokie.engine.model_ids import (
    DEFAULT_DEVICE,
    SPLEETER_MODEL,
    UVR_MODEL,
    UVR_VOCALS_MODEL,
    force_device,
    required_device,
)
from rhythmokie.engine.sheet_alignment import sheet_timeline
from rhythmokie.storage import safe_folder_name
from rhythmokie.stream import build_playback_state
from rhythmokie.ui.about_tab import AboutTab
from rhythmokie.ui.equalizer import EqualizerWidget
from rhythmokie.ui.jobs import JobRunner
from rhythmokie.ui.library_panel import LibraryPanel
from rhythmokie.ui.song_sheet import SongSheetWindow
from rhythmokie.ui.stem_controls import StemControls
from rhythmokie.ui.stream_tab import StreamTab
from rhythmokie.ui.theme import ProfileBackground, apply_theme


def clock_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class MainWindow(QMainWindow):
    def __init__(self, library_root: Path | None = None):
        super().__init__()
        self.setWindowTitle("Rhythmokie — Vocal & Rhythm Studio")
        self.resize(1180, 980)
        self.setMinimumSize(640, 560)
        apply_theme()
        self.source: Path | None = None
        self.last_folder: Path | None = None
        self._close_pending = False
        self._window_closing = False
        self._queue_busy = False
        self._busy_active = False
        self._playing_state = False
        self._last_percent = 0.0
        self._status_message = "Ready · Audio stays on this computer."
        self._current_result: dict | None = None
        self._mode_indices: dict[tuple[bool, bool], int] = {}
        self._index_modes: dict[int, tuple[bool, bool]] = {}
        self._pending_seek = None
        self._upgrade_id = None
        self._upgrade_failed: set[str] = set()
        self._lyrics_target: dict | None = None
        self._stem_players: dict[str, QMediaPlayer] = {}
        self._stem_outputs: dict[str, QAudioOutput] = {}
        self._stem_buttons: dict[str, QPushButton] = {}
        self._stem_paths: dict[str, str] = {}
        self._updating_stem_checks = False
        self.song_window: SongSheetWindow | None = None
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
        if hasattr(self.runner, "progress_percent"):
            self.runner.progress_percent.connect(self._progress_percent)
        self.runner.succeeded.connect(self._completed)
        self.runner.failed.connect(self._failed)
        self.runner.cancelled.connect(self._job_cancelled)
        self.runner.finished.connect(self._job_finished)
        self.lyrics_runner = JobRunner(self)
        self.lyrics_runner.succeeded.connect(self._lyrics_loaded)
        self.lyrics_runner.failed.connect(
            lambda message: self._status(f"Cannot load song sheet: {message}")
        )
        self.lyrics_runner.finished.connect(self._lyrics_finished)
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.8)
        self.player.setAudioOutput(self.audio_output)
        self.player.positionChanged.connect(self._position_changed)
        self.player.durationChanged.connect(self._duration_changed)
        self.player.playbackStateChanged.connect(self._playback_changed)
        self.player.errorOccurred.connect(self._playback_error)
        self.player.mediaStatusChanged.connect(self._media_status_changed)
        self._build_ui()
        self._set_busy(False)
        self._update_stream_state()

    def _build_ui(self) -> None:
        root = ProfileBackground()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(root)
        scroll.setStyleSheet("QScrollArea { border: 0; }")
        self.setCentralWidget(scroll)
        layout = QVBoxLayout(root)
        self.root_layout = layout
        root.setMaximumWidth(1800)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)
        title = QLabel("Rhythmokie")
        title.setObjectName("title")
        title_row = QHBoxLayout()
        title_row.addWidget(title, 1)
        self.lyrics_search_button = QPushButton("မြန်မာ သီချင်း စာသား/chord ရှာရန်")
        self.lyrics_search_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://studiomaj7.com"))
        )
        title_row.addWidget(self.lyrics_search_button)
        self.english_lyrics_search_button = QPushButton("English သီချင်း စာသား/chord ရှာရန်")
        self.english_lyrics_search_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://www.chordie.com"))
        )
        title_row.addWidget(self.english_lyrics_search_button)
        layout.addLayout(title_row)
        self.source_tabs = QTabWidget()
        self.source_tabs.setMinimumHeight(270)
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
        self.model.addItem("Spleeter 2stems · CPU vocal removal", SPLEETER_MODEL)
        self.model.addItem("Multi-track · XLANCE MSR (8 stems · NVIDIA GPU)", UVR_MODEL)
        self.model.addItem("Vocals only · XLANCE MSR (NVIDIA GPU)", UVR_VOCALS_MODEL)
        self.device = QComboBox()
        for text, value in (
            ("CPU (Spleeter 2stems)", "cpu"),
            ("NVIDIA CUDA (XLANCE MSR required)", "cuda"),
        ):
            self.device.addItem(text, value)
        self.device.setEnabled(False)
        self.model.currentIndexChanged.connect(self._sync_device)
        self._sync_device()
        settings.setColumnStretch(1, 1)
        local_layout.addLayout(settings)

        options = QHBoxLayout()
        model_label = QLabel("Model")
        model_label.setProperty("headerLabel", True)
        options.addWidget(model_label)
        options.addWidget(self.model, 1)
        device_label = QLabel("Device")
        device_label.setProperty("headerLabel", True)
        options.addWidget(device_label)
        options.addWidget(self.device)
        layout.addLayout(options)

        self.prepare_button = QPushButton("Prepare song")
        self.prepare_button.setObjectName("primary")
        self.prepare_button.clicked.connect(lambda: self._start("practice"))
        self.action_buttons = [self.prepare_button]
        local_layout.addWidget(self.prepare_button)
        self.library_panel = LibraryPanel(
            self._library_root,
            lambda: (
                self.model.currentData(),
                force_device(self.model.currentData(), self.device.currentData()),
            ),
            self,
        )
        self.library_panel.song_selected.connect(self._library_song_selected)
        self.library_panel.progress.connect(self._status)
        if hasattr(self.library_panel, "progress_percent"):
            self.library_panel.progress_percent.connect(self._progress_percent)
        self.library_panel.activity_changed.connect(self._queue_activity)
        self.library_panel.selection_updated.connect(self._update_song_controls)
        self.library_panel.task_succeeded.connect(self._task_succeeded)
        self.library_panel.task_failed.connect(self._task_failed)
        self.library_panel.task_cancelled.connect(self._task_cancelled)
        self.backup_button = self.library_panel.backup_button
        self.data_backup_button = self.library_panel.backup_button
        self.restore_button = self.library_panel.restore_button
        self.source_tabs.addTab(self.library_panel, "YouTube queue & library")
        self.source_tabs.addTab(local, "Local audio tools")
        self.source_tabs.currentChanged.connect(self._update_song_controls)
        layout.addWidget(self.source_tabs)

        controls = QHBoxLayout()
        self.vocal_button = QPushButton("Vocal: Off")
        self.vocal_button.setCheckable(True)
        self.vocal_button.setToolTip("မူလအဆိုတော်အသံ ဖျောက်/ထည့်ရန်")
        self.vocal_button.toggled.connect(self._toggle_stems)
        self.rhythm_button = QPushButton("Rhythm: On")
        self.rhythm_button.setCheckable(True)
        self.rhythm_button.setChecked(True)
        self.rhythm_button.setToolTip("Rhythm guitar တီးခတ်မှု ဖျောက်/ထည့်ရန်")
        self.rhythm_button.toggled.connect(self._toggle_stems)
        self.sing_button = self.library_panel.sing_button
        self.sing_button.setText("Sing selected")
        self.sing_button.clicked.disconnect()
        self.sing_button.clicked.connect(self._sing_selected)
        for button in (self.vocal_button, self.rhythm_button, self.sing_button):
            button.setMinimumHeight(48)
            controls.addWidget(button, 1)
        layout.addLayout(controls)

        sheet_row = QHBoxLayout()
        self.lyrics_url = QLineEdit()
        self.lyrics_url.setPlaceholderText(
            "Chords / lyrics link (optional): https://studiomaj7.com/songs/2156/ "
            "or https://www.chordie.com/source-songs/6721409/"
        )
        self.lyrics_url.returnPressed.connect(self._load_sheet_link)
        self.load_sheet_button = QPushButton("Load chords / lyrics")
        self.load_sheet_button.clicked.connect(self._load_sheet_link)
        self.clear_sheet_button = QPushButton("AI chords only")
        self.clear_sheet_button.clicked.connect(self._clear_sheet)
        sheet_row.addWidget(self.lyrics_url, 1)
        sheet_row.addWidget(self.load_sheet_button)
        sheet_row.addWidget(self.clear_sheet_button)
        layout.addLayout(sheet_row)
        self.sheet_target = QLabel("Chords / lyrics link ထည့်ရန် သီချင်းတစ်ပုဒ်ကို အရင်ဖွင့်ပါ။")
        self.sheet_target.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.sheet_target)

        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%p%")
        progress_row.addWidget(self.progress, 1)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel_active)
        progress_row.addWidget(self.cancel_button)
        layout.addLayout(progress_row)
        self.status = QLabel(self._status_message)
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)

        playback_row = QHBoxLayout()
        self.track = QComboBox()
        self.track.currentIndexChanged.connect(self._select_track)
        playback_row.addWidget(self.track, 1)
        self.equalizer = EqualizerWidget(self)
        playback_row.addWidget(self.equalizer)
        self.play_button = QPushButton("Play")
        self.play_button.clicked.connect(self._toggle_play)
        playback_row.addWidget(self.play_button)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self._stop_playback)
        playback_row.addWidget(self.stop_button)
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
        self.volume.valueChanged.connect(self._set_volume)
        seek_row.addWidget(self.volume)
        layout.addLayout(seek_row)

        self.stem_controls = StemControls(
            hint="Choose which separated tracks to hear. Active buttons are highlighted."
        )
        self.stem_controls.stem_toggled.connect(self._stem_toggled)
        self._stem_buttons = self.stem_controls.buttons
        self.stem_panel = self.stem_controls
        self.stem_hint = self.stem_controls.hint
        layout.addWidget(self.stem_panel)
        self.stream_tab = StreamTab(self)
        self.source_tabs.addTab(self.stream_tab, "WiFi Stream")
        self.about_tab = AboutTab(self)
        self.source_tabs.addTab(self.about_tab, "About")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not hasattr(self, "root_layout") or not hasattr(self, "source_tabs"):
            return
        compact = self.width() < 850
        margin = 10 if compact else 20
        self.root_layout.setContentsMargins(margin, margin, margin, margin)
        self.root_layout.setSpacing(8 if compact else 14)
        self.source_tabs.setMinimumHeight(230 if compact else 270)

    def load_source(self, path: Path) -> None:
        if self.runner.busy:
            return
        self.player.stop()
        if self.song_window:
            self.song_window.close()
        self._current_result = None
        self._configure_stems({})
        self.lyrics_url.clear()
        self.sheet_target.setText("Chords / lyrics link ထည့်ရန် Prepare song ကို အရင်လုပ်ပါ။")
        self._mode_indices = {(True, True): 0}
        self._index_modes = {0: (True, True)}
        self._pending_seek = None
        self.source = path.resolve()
        self.file_label.setText(self.source.name)
        self.file_label.setToolTip(str(self.source))
        self.track.clear()
        self.track.addItem("Original", str(self.source))
        self.last_folder = None
        self.progress.setValue(0)
        self._status("Ready. Choose an action.")
        self._set_busy(False)
        self._update_stream_state()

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

    def _sync_device(self, *_args) -> None:
        model = self.model.currentData()
        wanted = required_device(model) or DEFAULT_DEVICE
        index = self.device.findData(wanted)
        if index >= 0:
            self.device.setCurrentIndex(index)
        if model == SPLEETER_MODEL:
            self.device.setToolTip("Spleeter 2stems is locked to CPU for low-spec/mobile use.")
        else:
            self.device.setToolTip(
                "XLANCE MSR models require an NVIDIA CUDA GPU and are locked to CUDA."
            )
        self._update_stream_state()

    def _stream_state(
        self,
        *,
        position_ms: int | float | None = None,
        duration_ms: int | float | None = None,
        playing: bool | None = None,
    ) -> dict:
        result = self._current_result
        if playing is None:
            playing = self._playing_state
        track = self.track.currentText() if hasattr(self, "track") and self.track.count() else ""
        model = (result or {}).get("separation_mode") or self.model.currentData()
        device = force_device(model, self.device.currentData())
        return build_playback_state(
            result,
            position_ms=self.player.position() if position_ms is None else position_ms,
            duration_ms=self.player.duration() if duration_ms is None else duration_ms,
            playing=playing,
            vocal_on=self.vocal_button.isChecked(),
            rhythm_on=self.rhythm_button.isChecked(),
            track=track,
            model=model or "",
            device=device or "",
        )

    def _update_stream_state(self, **overrides) -> None:
        tab = getattr(self, "stream_tab", None)
        if tab is not None:
            tab.set_playback_state(self._stream_state(**overrides))

    def _set_busy(self, busy: bool) -> None:
        self.library_panel.set_external_busy(busy)
        queue_busy = self._queue_busy
        # Local tools can keep adding jobs to the shared queue while it works.
        for widget in (
            self.open_button,
            self.browse_output,
            self.output_path,
            self.model,
        ):
            widget.setEnabled(not busy)
        self.device.setEnabled(False)
        for button in self.action_buttons:
            button.setEnabled(not busy and self.source is not None)
        self.cancel_button.setEnabled(busy or queue_busy)
        self.play_button.setEnabled(self.track.count() > 0)
        self.stop_button.setEnabled(self.track.count() > 0)
        self.folder_button.setEnabled(self.last_folder is not None)
        busy_now = busy or queue_busy
        if busy_now and not self._busy_active:
            self._last_percent = 0.0
            self.progress.setValue(0)
        self._busy_active = busy_now
        self.progress.setRange(0, 100)
        if not busy_now:
            self.status.setText(self._status_message)
        elif self._last_percent is not None:
            self.status.setText(f"{self._last_percent:.0f}% · {self._status_message}")
        self._update_song_controls()

    def _update_song_controls(self, *args) -> None:
        if not hasattr(self, "vocal_button"):
            return
        vocal, rhythm = self.vocal_button.isChecked(), self.rhythm_button.isChecked()
        self.vocal_button.setText("Vocal: On" if vocal else "Vocal: Off")
        self.rhythm_button.setText("Rhythm: On" if rhythm else "Rhythm: Off")
        self.vocal_button.setEnabled((not vocal, rhythm) in self._mode_indices)
        self.rhythm_button.setEnabled((vocal, not rhythm) in self._mode_indices)
        if self._stem_paths:
            self.vocal_button.setEnabled(False)
            self.rhythm_button.setEnabled(False)
        if self.song_window:
            self.song_window.set_mix_state(
                vocal, rhythm, self.vocal_button.isEnabled(), self.rhythm_button.isEnabled()
            )
        if self.source_tabs.currentIndex() == 0:
            song = self.library_panel.selected()
            available = bool(song and song["status"] == "ready")
        else:
            available = bool(self._current_result and self._current_result.get("analysis"))
        self.sing_button.setEnabled(available and not self.runner.busy)
        has_song = bool(self._current_result and self._current_result.get("analysis"))
        self.lyrics_url.setEnabled(has_song)
        self.load_sheet_button.setEnabled(has_song and not self.lyrics_runner.busy)
        self.clear_sheet_button.setEnabled(has_song)

    def _toggle_stems(self, checked=False) -> None:
        mode = self.vocal_button.isChecked(), self.rhythm_button.isChecked()
        index = self._mode_indices.get(mode)
        if index is not None and index != self.track.currentIndex():
            if self._pending_seek is None:
                self._pending_seek = (
                    self.player.position(),
                    self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState,
                )
            self.track.setCurrentIndex(index)
        elif index is None:
            active = self._index_modes.get(self.track.currentIndex())
            if active:
                for button, checked in zip((self.vocal_button, self.rhythm_button), active):
                    button.blockSignals(True)
                    button.setChecked(checked)
                    button.blockSignals(False)
        self._update_song_controls()
        self._update_stream_state()

    def _start(self, action: str) -> None:
        if self.source is None or self.runner.busy:
            return
        if not self.output_path.text().strip():
            QMessageBox.warning(self, "Export folder", "Choose an export folder first.")
            return
        cache = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
        model = self.model.currentData()
        device = force_device(model, self.device.currentData())
        arguments = [
            "--source",
            str(self.source),
            "--output",
            str(Path(self.output_path.text()).expanduser()),
            "--cache",
            str(Path(cache) / "stems"),
            "--action",
            action,
            "--model",
            model,
            "--device",
            device,
        ]
        if self.library_panel.queue_task(arguments, kind="local", label=self.source.name):
            self._status(f"Queued for processing: {self.source.name}")
            self._set_busy(self.runner.busy)
            return
        self._set_busy(True)
        self._status("Starting audio engine…")
        self.runner.start(arguments)

    def _status(self, message: str) -> None:
        self._status_message = message
        if self._busy_active:
            self.status.setText(f"{self._last_percent:.0f}% · {message}")
        else:
            self.status.setText(message)

    def _progress_percent(self, percent: float) -> None:
        value = max(0.0, min(100.0, float(percent)))
        self._last_percent = value
        self.progress.setValue(round(value))
        if self._busy_active:
            self.status.setText(f"{value:.0f}% · {self._status_message}")

    def _completed(self, result: dict) -> None:
        previous = self._current_result
        preserve = bool(
            previous and result.get("song_id") and previous.get("song_id") == result.get("song_id")
        )
        resume = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        position = self.player.position()
        if not result.get("song_id") and self.source:
            identity = hashlib.sha256(str(self.source.resolve()).encode()).hexdigest()
            data_root = Path(
                QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
            )
            title = result.get("title") or self.source.stem or "song"
            title_folder = safe_folder_name(title, fallback=identity[:12])
            override = data_root / "song-sheets" / title_folder / f"{identity}.json"
            result["lyrics_override_path"] = str(override)
            candidates = [
                override,
                data_root / "song-sheets" / f"{identity}.json",
                Path(result.get("folder", "")) / "user_lyrics.json",
            ]
            for candidate in candidates:
                if not candidate or not candidate.is_file():
                    continue
                try:
                    saved = json.loads(candidate.read_text(encoding="utf-8"))
                    if isinstance(saved, dict) and saved.get("status") in ("linked", "imported"):
                        result["lyrics"] = saved
                        break
                except (OSError, ValueError):
                    continue
        self._current_result = result
        self.lyrics_url.setText(result.get("lyrics", {}).get("source_url", ""))
        self.sheet_target.setText(f"Chords / lyrics for: {result.get('title', 'Current song')}")
        self.sheet_target.setToolTip(result.get("lyrics_override_path", ""))
        self.last_folder = Path(result["folder"])
        tracks = result.get("tracks", {})
        if not tracks:
            tracks = {"vocal_off_rhythm_on": result["audio"]}
            if self.source:
                tracks["vocal_on_rhythm_on"] = str(self.source)
        self.track.blockSignals(True)
        self.track.clear()
        self._mode_indices = {}
        self._index_modes = {}
        for name, path in tracks.items():
            vocal = name.startswith("vocal_on_")
            rhythm = name.endswith("rhythm_on")
            index = self.track.count()
            label = (
                f"{result.get('title', 'Song')} · Vocal {'On' if vocal else 'Off'} · "
                f"Rhythm {'On' if rhythm else 'Off'}"
            )
            self.track.addItem(label, path)
            self._mode_indices[vocal, rhythm] = index
            self._index_modes[index] = vocal, rhythm
        selected = (
            (self.vocal_button.isChecked(), self.rhythm_button.isChecked())
            if preserve
            else (False, True)
        )
        index = self._mode_indices.get(selected, 0)
        self.track.setCurrentIndex(index)
        self.track.blockSignals(False)
        self._pending_seek = (position, resume) if preserve else None
        self._select_track(index)
        self._configure_stems(result.get("stems", {}))
        self._last_percent = 100.0
        self.progress.setValue(100)
        if self.song_window:
            self.song_window.set_song(result)
        self._update_song_controls()
        self._status(f"Done · Exported to {self.last_folder}")
        self._update_stream_state()

    def _failed(self, message: str) -> None:
        self._status("Processing failed. Check the details and try again.")
        box = QMessageBox(QMessageBox.Icon.Warning, "Processing failed", "Audio processing failed.")
        box.setInformativeText(message)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.exec()

    def _job_finished(self) -> None:
        self._upgrade_id = None
        self.library_panel.refresh()
        self._set_busy(False)
        if self._close_pending and not self._queue_busy and not self.lyrics_runner.busy:
            self.close()

    def _job_cancelled(self) -> None:
        controller = self.library_panel.controller
        if self._upgrade_id and controller:
            controller.library.update(
                self._upgrade_id, status="cancelled", error="Cancelled by user."
            )
        self._status("Cancelled. You can retry this song.")

    @staticmethod
    def _task_source(task) -> Path | None:
        arguments = task.arguments
        try:
            return Path(arguments[arguments.index("--source") + 1]).resolve()
        except (ValueError, IndexError, OSError):
            return None

    def _task_succeeded(self, task_id: str, result: dict) -> None:
        controller = self.library_panel.controller
        task = controller.get_task(task_id) if controller else None
        if task is None:
            return
        if task.kind in ("local", "upgrade"):
            song_id = result.get("song_id")
            if task.kind == "upgrade":
                self._upgrade_id = None
                if song_id:
                    self._upgrade_failed.discard(song_id)
            source = self._task_source(task)
            if (
                task.kind == "upgrade"
                and song_id
                and self._current_result
                and song_id == self._current_result.get("song_id")
            ) or (task.kind == "local" and self.source is not None and source == self.source):
                self._completed(result)
                return
            if not self.last_folder and result.get("folder"):
                self.last_folder = Path(result["folder"])
                self.folder_button.setEnabled(True)
            self._status(f"Finished queued job: {task.label} · {result.get('folder', '')}")
            return
        if (
            result.get("song_id")
            and self._current_result
            and result["song_id"] == self._current_result.get("song_id")
        ):
            self._completed(result)

    def _task_failed(self, task_id: str, message: str) -> None:
        controller = self.library_panel.controller
        task = controller.get_task(task_id) if controller else None
        label = task.label if task else "Queued job"
        if task is not None and task.kind == "upgrade":
            if self._upgrade_id:
                self._upgrade_failed.add(self._upgrade_id)
            self._upgrade_id = None
        self._status(f"{label} failed: {message}")

    def _task_cancelled(self, task_id: str) -> None:
        controller = self.library_panel.controller
        task = controller.get_task(task_id) if controller else None
        label = task.label if task else "Queued job"
        if task is not None and task.kind == "upgrade" and self._upgrade_id:
            self._upgrade_failed.add(self._upgrade_id)
            if controller:
                controller.library.update(
                    self._upgrade_id, status="cancelled", error="Cancelled by user."
                )
                controller.changed.emit()
            self._upgrade_id = None
        self._status(f"Cancelled: {label}")

    def _queue_activity(self, busy: bool) -> None:
        self._queue_busy = busy
        self._set_busy(self.runner.busy)
        current_id = (self._current_result or {}).get("song_id")
        if (
            self._close_pending
            and not busy
            and not self.runner.busy
            and not self.lyrics_runner.busy
        ):
            self.close()
        elif (
            not busy
            and not self._window_closing
            and not self.runner.busy
            and self.song_window
            and self._current_result
            and not self._current_result.get("practice_ready")
            and current_id not in self._upgrade_failed
        ):
            self._upgrade_practice(self._current_result)

    def _cancel_active(self) -> None:
        controller = self.library_panel.controller
        if controller and (controller.active_id or controller.active_task):
            controller.cancel_current()
        else:
            self.runner.cancel()

    def _library_song_selected(self, result: dict) -> None:
        if self.runner.busy:
            return
        self.player.stop()
        self.track.clear()
        self.source = None
        self._completed(result)
        self._set_busy(self.runner.busy)
        self._status(f"Ready to sing · {result['title']}")
        self._open_song_window(result)
        self.player.play()
        song_id = result.get("song_id")
        if song_id:
            self._upgrade_failed.discard(song_id)
        if not result.get("practice_ready") and not self._queue_busy:
            self._upgrade_practice(result)

    def _upgrade_practice(self, result: dict) -> None:
        if self.runner.busy or self._window_closing or not result.get("song_id"):
            return
        controller = self.library_panel.controller
        if controller:
            self._upgrade_id = result["song_id"]
            arguments = [
                "--library",
                str(controller.library.root),
                "--song",
                result["song_id"],
            ]
            task_id = self.library_panel.queue_task(
                arguments,
                kind="upgrade",
                label=f"Preparing {result.get('title', 'song')}",
            )
            if task_id:
                self._status("Preparing Vocal/Rhythm guitar controls and AI chords…")
                return
            self.runner.start(arguments)
            self._set_busy(True)
            self._status("Preparing Vocal/Rhythm guitar controls and AI chords…")

    def _sing_selected(self) -> None:
        if self.source_tabs.currentIndex() == 0:
            self.library_panel._sing()
        elif self._current_result:
            self._open_song_window(self._current_result)
            self.player.play()

    def _open_song_window(self, result: dict) -> None:
        if self.song_window:
            self.song_window.close()
        self.song_window = SongSheetWindow(result, self)
        self.song_window.seek_requested.connect(self.player.setPosition)
        self.song_window.playback_requested.connect(self._toggle_play)
        self.song_window.stop_requested.connect(self._stop_playback)
        self.song_window.sync_requested.connect(self._sync_sheet_line)
        self.song_window.vocal_requested.connect(self.vocal_button.setChecked)
        self.song_window.rhythm_requested.connect(self.rhythm_button.setChecked)
        self.song_window.stem_requested.connect(self._song_stem_requested)
        self.song_window.lyrics_imported.connect(self._import_lyrics)
        self.song_window.closed.connect(self._song_window_closed)
        self.song_window.show()
        self.song_window.raise_()
        self.song_window.position_changed(self.player.position())
        self.song_window.play_button.setText(self.play_button.text())
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.song_window.set_playing(playing)
        self.equalizer.set_active(playing)
        self._update_song_controls()

    def _song_window_closed(self):
        self.song_window = None
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()

    def _import_lyrics(self, lyrics: dict, target: dict | None = None):
        result = target or self._current_result
        if result:
            path = Path(
                result.get(
                    "lyrics_override_path",
                    str(Path(result["folder"]) / "user_lyrics.json"),
                )
            )
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix(".json.part")
                temporary.write_text(
                    json.dumps(lyrics, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                temporary.replace(path)
            except OSError as error:
                self._status(f"Cannot save lyrics: {error}")
                return
            if not result.get("song_id") and result.get("folder"):
                # Local songs keep a copy beside their audio/chords as well as in
                # the per-title application-data folder used for restart lookup.
                mirror = Path(result["folder"]) / "user_lyrics.json"
                if mirror.resolve() != path.resolve():
                    try:
                        mirror.parent.mkdir(parents=True, exist_ok=True)
                        temporary = mirror.with_suffix(".json.part")
                        temporary.write_text(
                            json.dumps(lyrics, ensure_ascii=False, indent=2),
                            encoding="utf-8",
                        )
                        temporary.replace(mirror)
                    except OSError:
                        pass
            result["lyrics"] = lyrics
            if self._current_result and path == Path(
                self._current_result.get("lyrics_override_path", "")
            ):
                self._current_result["lyrics"] = lyrics
                self.lyrics_url.setText(lyrics.get("source_url", ""))
                if self.song_window:
                    self.song_window.set_song(self._current_result)
                    self.song_window.position_changed(self.player.position())
            self._update_stream_state()
            return True
        return False

    def _load_sheet_link(self):
        if not self._current_result or self.lyrics_runner.busy:
            return
        from rhythmokie.engine.song_links import song_url

        try:
            url = song_url(self.lyrics_url.text())
        except ValueError as error:
            self._status(str(error))
            return
        self._lyrics_target = dict(self._current_result)
        self.lyrics_runner.start(["--lyrics-url", url])
        self._update_song_controls()
        self._status("Loading chords and lyrics for the current song…")

    def _lyrics_loaded(self, result):
        if self._lyrics_target and not self._window_closing:
            if self._import_lyrics(result["lyrics"], self._lyrics_target):
                self._status("Chords and lyrics saved on this computer. Sheet timing is estimated.")

    def _lyrics_finished(self):
        self._lyrics_target = None
        self._update_song_controls()
        if self._close_pending and not self.runner.busy and not self._queue_busy:
            self.close()

    def _clear_sheet(self):
        if self.lyrics_runner.busy:
            self._lyrics_target = None
            self.lyrics_runner.cancel()
        if self._import_lyrics(empty_lyrics()):
            self._status("Showing AI chords only. The supplied sheet has been removed.")

    def _sync_sheet_line(self, line: int):
        if not self._current_result:
            return
        lyrics = dict(self._current_result.get("lyrics", {}))
        if lyrics.get("status") not in ("linked", "imported") or line < 0:
            return
        points = [point for point in lyrics.get("sync_points", []) if point["line"] != line]
        points.append({"line": line, "time": self.player.position() / 1000})
        lyrics["sync_points"] = points
        try:
            sheet_timeline(self._current_result["analysis"], lyrics)
        except ValueError as error:
            self._status(str(error))
            return
        if self._import_lyrics(lyrics):
            self._status("Line timing saved on this computer.")

    def _select_track(self, index: int) -> None:
        path = self.track.itemData(index)
        self.player.setSource(QUrl.fromLocalFile(path) if path else QUrl())
        if index in self._index_modes:
            vocal, rhythm = self._index_modes[index]
            for button, checked in ((self.vocal_button, vocal), (self.rhythm_button, rhythm)):
                button.blockSignals(True)
                button.setChecked(checked)
                button.blockSignals(False)
            self._update_song_controls()
        self._update_stream_state()

    def _configure_stems(self, stems: dict[str, str]) -> None:
        for player in self._stem_players.values():
            player.stop()
            player.deleteLater()
        for output in self._stem_outputs.values():
            output.deleteLater()
        self._stem_players.clear()
        self._stem_outputs.clear()
        self._stem_paths = dict(stems or {})
        self.stem_panel.setVisible(bool(self._stem_paths))
        self.stem_controls.set_stems(self._stem_paths)
        self._updating_stem_checks = True
        try:
            for name, button in self._stem_buttons.items():
                # Default to a karaoke mix; the user can enable vocals or mute
                # any other stem while playback continues.
                self.stem_controls.set_state(
                    name, name in self._stem_paths and name != "vocals"
                )
        finally:
            self._updating_stem_checks = False
        if self._stem_paths:
            for name, path in self._stem_paths.items():
                if name not in self._stem_buttons:
                    continue
                output = QAudioOutput(self)
                output.setVolume(self.volume.value() / 100)
                player = QMediaPlayer(self)
                player.setAudioOutput(output)
                player.setSource(QUrl.fromLocalFile(path))
                self._stem_outputs[name] = output
                self._stem_players[name] = player
            if self.song_window:
                for name, button in self._stem_buttons.items():
                    self.song_window.set_stem_state(name, button.isChecked())
            self.audio_output.setVolume(0)
        else:
            self.audio_output.setVolume(self.volume.value() / 100)
        self.vocal_button.setEnabled(not self._stem_paths)
        self.rhythm_button.setEnabled(not self._stem_paths)
        self._update_song_controls()
        self._update_stream_state()

    def _stem_toggled(self, name: str, enabled: bool) -> None:
        if self._updating_stem_checks:
            return
        player = self._stem_players.get(name)
        if player is None:
            return
        if enabled:
            player.setPosition(self.player.position())
            if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                player.play()
        else:
            player.pause()
        if self.song_window:
            self.song_window.set_stem_state(name, enabled)
        self._update_stream_state()

    def _song_stem_requested(self, name: str, enabled: bool) -> None:
        button = self._stem_buttons.get(name)
        if button is not None and button.isEnabled():
            button.setChecked(enabled)

    def _sync_stem_players(self, state: QMediaPlayer.PlaybackState | None = None) -> None:
        if state is None:
            state = self.player.playbackState()
        position = self.player.position()
        for name, player in self._stem_players.items():
            button = self._stem_buttons.get(name)
            if button is None or not button.isChecked():
                player.pause()
                continue
            if abs(player.position() - position) > 250:
                player.setPosition(position)
            if state == QMediaPlayer.PlaybackState.PlayingState:
                player.play()
            else:
                player.pause()

    def _set_volume(self, value: int) -> None:
        self.audio_output.setVolume(0 if self._stem_paths else value / 100)
        for output in self._stem_outputs.values():
            output.setVolume(value / 100)

    def _media_status_changed(self, status):
        if self._pending_seek and status in (
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
        ):
            position, resume = self._pending_seek
            self._pending_seek = None
            self.player.setPosition(position)
            if resume:
                self.player.play()

    def _toggle_play(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _stop_playback(self):
        self._pending_seek = None
        self.player.stop()
        self.player.setPosition(0)
        self._position_changed(0)
        self._playback_changed(QMediaPlayer.PlaybackState.StoppedState)

    def _playback_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self._playing_state = playing
        self.play_button.setText("Pause" if playing else "Play")
        self.equalizer.set_active(playing)
        self._sync_stem_players(state)
        if self.song_window:
            self.song_window.play_button.setText(self.play_button.text())
            self.song_window.set_playing(playing)
        self._update_stream_state(playing=playing)

    def _duration_changed(self, milliseconds: int) -> None:
        self.seek.setRange(0, milliseconds)
        self._position_changed(self.player.position())

    def _position_changed(self, milliseconds: int) -> None:
        if self._stem_players:
            self._sync_stem_players()
        if self.song_window:
            self.song_window.position_changed(milliseconds)
        if not self.seek.isSliderDown():
            self.seek.setValue(milliseconds)
        self.time.setText(
            f"{clock_time(milliseconds / 1000)} / {clock_time(self.player.duration() / 1000)}"
        )
        self._update_stream_state(position_ms=milliseconds)
    def _playback_error(self, error, message: str) -> None:
        self._status(f"Playback unavailable: {message}")

    def _open_folder(self) -> None:
        if self.last_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_folder)))

    def closeEvent(self, event) -> None:
        self._window_closing = True
        controller = self.library_panel.controller
        if self.runner.busy or self.lyrics_runner.busy or (controller and controller.busy):
            self._close_pending = True
            if controller:
                controller.close()
            self.runner.cancel()
            self.lyrics_runner.cancel()
            event.ignore()
        else:
            self._close_pending = False
            if controller:
                controller.close()
            self.equalizer.set_active(False)
            self.player.stop()
            if self.song_window:
                self.song_window.close()
            for player in self._stem_players.values():
                player.stop()
            if hasattr(self, "stream_tab"):
                self.stream_tab.shutdown()
            event.accept()
