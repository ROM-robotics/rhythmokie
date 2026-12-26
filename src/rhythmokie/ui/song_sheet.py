import html
from bisect import bisect_right

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPinchGesture,
    QPushButton,
    QScrollArea,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.engine.lyrics import parse_lyrics
from rhythmokie.engine.sheet_alignment import sheet_rows as sheet_rows
from rhythmokie.engine.sheet_alignment import sheet_timeline
from rhythmokie.ui.chord_display import AnimatedChord
from rhythmokie.ui.equalizer import EqualizerWidget
from rhythmokie.ui.stem_controls import StemControls
from rhythmokie.ui.theme import COLORS, ProfileBackground, apply_theme


class FitLyricsView(QTextBrowser):
    """Show the whole sheet without scrolling; zoom activates scroll mode.

    The view starts in fit-to-view mode: the font shrinks until the complete
    lyrics fit in the visible area and wheel scrolling is disabled, keeping the
    page still during playback. Ctrl+wheel, pinch or the zoom controls switch
    to a zoomed, scrollable mode.
    """

    MIN_FONT_PX = 1
    MAX_ZOOM = 4.0
    zoom_changed = Signal(float, bool)

    def __init__(self, base_font_px: int = 19, padding: int = 14, parent=None):
        super().__init__(parent)
        self._base_font_px = base_font_px
        self._padding = padding
        self._fit_font_px = base_font_px
        self._zoom_factor = 1.0
        self._fit_mode = True
        self._adjusting = False
        self._widget_pixel_size = 0
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setOpenLinks(False)
        self.document().setDocumentMargin(0)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.grabGesture(Qt.GestureType.PinchGesture)
        self._set_pixel_size(base_font_px)

    @property
    def fit_mode(self) -> bool:
        return self._fit_mode

    @property
    def zoom_factor(self) -> float:
        return self._zoom_factor

    @property
    def fit_font_pixel_size(self) -> int:
        return self._fit_font_px

    def setHtml(self, html_content: str) -> None:
        super().setHtml(html_content)
        self.fit_to_view()

    def _set_pixel_size(self, pixel_size: int, *, widget: bool = True) -> None:
        pixel_size = max(self.MIN_FONT_PX, int(pixel_size))
        document = self.document()
        font = document.defaultFont()
        if font.pixelSize() != pixel_size:
            font.setPixelSize(pixel_size)
            document.setDefaultFont(font)
        if widget and self._widget_pixel_size != pixel_size:
            self._widget_pixel_size = pixel_size
            # The app-wide stylesheet sets a font size on QWidget; this inline
            # rule keeps the fitted document font from being reset to 14 px.
            self.setStyleSheet(f"font-size: {pixel_size}px; padding: {self._padding}px;")

    def _fits(self, pixel_size: int, width: int, height: int) -> bool:
        self._set_pixel_size(pixel_size, widget=False)
        document = self.document()
        document.setTextWidth(width)
        size = document.documentLayout().documentSize()
        return size.width() <= width + 1 and size.height() <= height + 1

    def _compute_fit_font(self) -> int:
        width = self.viewport().width()
        height = self.viewport().height()
        if width < 20 or height < 20:
            return self._base_font_px
        low = self.MIN_FONT_PX
        high = max(low, self._base_font_px)
        if self._fits(high, width, height):
            return high
        if not self._fits(low, width, height):
            return low
        while low < high:
            middle = (low + high + 1) // 2
            if self._fits(middle, width, height):
                low = middle
            else:
                high = middle - 1
        return low

    def _apply_state(self) -> None:
        if self._adjusting:
            return
        try:
            self._adjusting = True
            if self._fit_mode:
                self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self._set_pixel_size(self._fit_font_px)
                self.verticalScrollBar().setValue(0)
                self.horizontalScrollBar().setValue(0)
            else:
                self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
                self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
                pixel_size = round(self._fit_font_px * self._zoom_factor)
                self._set_pixel_size(pixel_size)
        finally:
            self._adjusting = False
        self.zoom_changed.emit(self._zoom_factor, self._fit_mode)

    def recalculate(self) -> None:
        if self._adjusting:
            return
        try:
            self._adjusting = True
            if self._fit_mode:
                self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self._fit_font_px = self._compute_fit_font()
        finally:
            self._adjusting = False
        self._apply_state()

    def fit_to_view(self) -> None:
        try:
            self._adjusting = True
            self._fit_mode = True
            self._zoom_factor = 1.0
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self._fit_font_px = self._compute_fit_font()
        finally:
            self._adjusting = False
        self._apply_state()

    def set_zoom(self, factor: float) -> None:
        factor = max(1.0, min(self.MAX_ZOOM, float(factor)))
        if factor <= 1.0001:
            self.fit_to_view()
            return
        self._fit_mode = False
        self._zoom_factor = factor
        if self._fit_font_px <= 0:
            self._fit_font_px = self._base_font_px
        self._apply_state()

    def zoom_in(self) -> None:
        self.set_zoom(self._zoom_factor * 1.1)

    def zoom_out(self) -> None:
        self.set_zoom(self._zoom_factor / 1.1)

    def reset_zoom(self) -> None:
        self.fit_to_view()

    def scrollToAnchor(self, name: str) -> None:
        # The fitted page must stay still; scrolling is available only after zooming.
        if self._fit_mode:
            return
        super().scrollToAnchor(name)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.recalculate()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self.recalculate)

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y() or event.pixelDelta().y()
            if delta:
                self.set_zoom(self._zoom_factor * (1.1 if delta > 0 else 1 / 1.1))
            event.accept()
            return
        if self._fit_mode:
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            key = event.key()
            if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
                self.zoom_in()
                event.accept()
                return
            if key == Qt.Key.Key_Minus:
                self.zoom_out()
                event.accept()
                return
            if key == Qt.Key.Key_0:
                self.reset_zoom()
                event.accept()
                return
        if self._fit_mode and event.key() in (
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_PageUp,
            Qt.Key.Key_PageDown,
            Qt.Key.Key_Home,
            Qt.Key.Key_End,
        ):
            event.accept()
            return
        super().keyPressEvent(event)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.NativeGesture:
            if event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
                value = getattr(event, "value", lambda: 0.0)()
                self.set_zoom(self._zoom_factor * max(0.5, 1.0 + value))
                event.accept()
                return True
        if event.type() == QEvent.Type.Gesture:
            pinch = event.gesture(Qt.GestureType.PinchGesture)
            if isinstance(pinch, QPinchGesture):
                if pinch.state() == Qt.GestureState.GestureStarted:
                    self._pinch_zoom = self._zoom_factor
                previous = pinch.lastScaleFactor() or 1.0
                current = pinch.scaleFactor() or 1.0
                if previous > 0:
                    target = getattr(self, "_pinch_zoom", self._zoom_factor) * (current / previous)
                    self.set_zoom(target)
                    self._pinch_zoom = self._zoom_factor
                event.accept(pinch)
                return True
        return super().event(event)


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"


def anchors(browser):
    found = {}
    block = browser.document().begin()
    while block.isValid():
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            for name in fragment.charFormat().anchorNames():
                found[name] = (fragment.position(), fragment.length())
            iterator += 1
        block = block.next()
    return found


def highlight(browser, ranges):
    selections = []
    for start, length in ranges:
        selection = QTextEdit.ExtraSelection()
        selection.cursor = QTextCursor(browser.document())
        selection.cursor.setPosition(start)
        selection.cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
        selection.format.setBackground(QColor(COLORS["button_secondary_hover"]))
        selection.format.setForeground(QColor(COLORS["foreground"]))
        selections.append(selection)
    browser.setExtraSelections(selections)


class SongSheetWindow(QMainWindow):
    seek_requested = Signal(int)
    playback_requested = Signal()
    stop_requested = Signal()
    sync_requested = Signal(int)
    lyrics_imported = Signal(dict)
    closed = Signal()
    vocal_requested = Signal(bool)
    rhythm_requested = Signal(bool)
    stem_requested = Signal(str, bool)

    def __init__(self, result: dict, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        apply_theme()
        self.resize(1100, 850)
        self.setMinimumSize(640, 540)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.result = result
        root = ProfileBackground()
        root.setMaximumWidth(1800)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 20, 28, 20)
        self.title = QLabel()
        self.title.setObjectName("sheetTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 23px; font-weight: 700;")
        layout.addWidget(self.title)
        controls = QHBoxLayout()
        self.equalizer = EqualizerWidget(self)
        controls.addWidget(self.equalizer)
        self.vocal_button = QPushButton("Vocal: Off")
        self.vocal_button.setCheckable(True)
        self.vocal_button.toggled.connect(self.vocal_requested)
        self.rhythm_button = QPushButton("Rhythm: On")
        self.rhythm_button.setCheckable(True)
        self.rhythm_button.setChecked(True)
        self.rhythm_button.toggled.connect(self.rhythm_requested)
        self.play_button = QPushButton("Play")
        self.play_button.clicked.connect(self.playback_requested)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop_requested)
        for button in (self.vocal_button, self.rhythm_button, self.play_button, self.stop_button):
            controls.addWidget(button)
        layout.addLayout(controls)
        self._playing = False
        self.stem_controls = StemControls(
            hint="Choose which separated tracks to hear. Active buttons are highlighted."
        )
        self.stem_controls.stem_toggled.connect(
            lambda name, enabled: self.stem_requested.emit(name, enabled)
        )
        self.stem_panel = self.stem_controls
        self.stem_hint = self.stem_controls.hint
        self.stem_buttons = self.stem_controls.buttons
        self._stem_state: dict[str, bool] = {}
        self._stem_song_key = None
        layout.addWidget(self.stem_panel)
        card = QFrame()
        card.setObjectName("card")
        body = QVBoxLayout(card)
        body.setContentsMargins(18, 14, 18, 14)
        body.setSpacing(12)
        layout.addWidget(card, 1)
        current_row = QHBoxLayout()
        ai_current = QVBoxLayout()
        ai_current.addWidget(QLabel("AI chord · ခန့်မှန်းချက်"))
        self.current = AnimatedChord()
        self.current.setStyleSheet("font-size: 42px;")
        ai_current.addWidget(self.current)
        current_row.addLayout(ai_current, 1)
        self.sheet_current_panel = QWidget()
        source_current = QVBoxLayout(self.sheet_current_panel)
        source_current.addWidget(QLabel("Sheet chord · စာသားထဲက chord"))
        self.source_current = AnimatedChord()
        self.source_current.setStyleSheet("font-size: 42px;")
        source_current.addWidget(self.source_current)
        current_row.addWidget(self.sheet_current_panel, 1)
        body.addLayout(current_row)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        body.addWidget(self.info)
        self.sync_panel = QWidget()
        sync_row = QHBoxLayout(self.sync_panel)
        sync_row.setContentsMargins(0, 0, 0, 0)
        self.line_select = QComboBox()
        self.line_select.setMinimumContentsLength(18)
        self.line_select.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        sync_row.addWidget(self.line_select, 1)
        self.sync_button = QPushButton("ဒီစာကြောင်းကို လက်ရှိအချိန်နဲ့ sync လုပ်ရန်")
        self.sync_button.clicked.connect(
            lambda: self.sync_requested.emit(self.line_select.currentIndex())
        )
        sync_row.addWidget(self.sync_button)
        body.addWidget(self.sync_panel)
        columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.sheet_columns = columns
        self.document = self._browser(fit=True)
        columns.addWidget(self.document, 3)
        self.ai_document = self._browser()
        self.ai_document.setStyleSheet("font-size: 17px; padding: 12px;")
        columns.addWidget(self.ai_document, 1)
        body.addLayout(columns, 1)
        footer = QHBoxLayout()
        self.follow = QCheckBox("Follow playback · လက်ရှိစာကြောင်းနောက် လိုက်ရန်")
        self.follow.setChecked(True)
        footer.addWidget(self.follow, 1)
        self.zoom_out_button = QPushButton("−")
        self.zoom_out_button.setToolTip("Zoom out · Ctrl+-")
        self.zoom_out_button.clicked.connect(self.zoom_out)
        self.fit_button = QPushButton("Fit")
        self.fit_button.setToolTip("Fit all lyrics in the window · Ctrl+0")
        self.fit_button.clicked.connect(self.fit_lyrics)
        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.setToolTip("Zoom in · Ctrl++ / Ctrl+wheel / pinch")
        self.zoom_in_button.clicked.connect(self.zoom_in)
        self.zoom_label = QLabel("Fit")
        self.zoom_label.setObjectName("muted")
        for widget in (
            self.zoom_out_button,
            self.fit_button,
            self.zoom_in_button,
            self.zoom_label,
        ):
            footer.addWidget(widget)
        body.addLayout(footer)
        self.document.zoom_changed.connect(self._zoom_changed)
        hint = QLabel(
            "Space: Play/Pause · အချိန်/chord ကို နှိပ်ပြီး သီချင်းရှေ့နောက် ရွှေ့နိုင်ပါတယ် · "
            "Ctrl+wheel / pinch နဲ့ zoom ဆွဲမှ scroll လုပ်ပြီး ကြည့်နိုင်ပါတယ်"
        )
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        body.addWidget(hint)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(root)
        scroll.setStyleSheet("QScrollArea { border: 0; }")
        self.setCentralWidget(scroll)
        shortcut = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        shortcut.activated.connect(self.playback_requested)
        for keys, callback in (
            ("Ctrl+Plus", self.zoom_in),
            ("Ctrl+=", self.zoom_in),
            ("Ctrl+-", self.zoom_out),
            ("Ctrl+0", self.fit_lyrics),
        ):
            zoom_shortcut = QShortcut(QKeySequence(keys), self)
            zoom_shortcut.activated.connect(callback)
        load = QAction("Load lyrics (.txt / .lrc)…", self)
        load.triggered.connect(self._load_lyrics)
        self.menuBar().addMenu("Lyrics").addAction(load)
        self.set_song(result)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "sheet_columns"):
            direction = (
                QBoxLayout.Direction.TopToBottom
                if self.width() < 900
                else QBoxLayout.Direction.LeftToRight
            )
            if self.sheet_columns.direction() != direction:
                self.sheet_columns.setDirection(direction)

    def _browser(self, *, fit: bool = False):
        if fit:
            browser = FitLyricsView(base_font_px=19, padding=14)
        else:
            browser = QTextBrowser()
        style = f"a {{color: {COLORS['indicator_active']}; text-decoration: none;}}"
        if fit:
            # Tight spacing lets long web sheets fit completely without scrolling.
            style += " p { margin: 0; } table { margin: 0; } td { padding: 0px 3px 0px 0px; }"
        browser.document().setDefaultStyleSheet(style)
        browser.setOpenLinks(False)
        browser.anchorClicked.connect(self._seek)
        return browser

    def _zoom_changed(self, factor: float, fit_mode: bool) -> None:
        self.zoom_label.setText("Fit" if fit_mode else f"{round(factor * 100)}%")

    def zoom_in(self) -> None:
        self.document.zoom_in()

    def zoom_out(self) -> None:
        self.document.zoom_out()

    def fit_lyrics(self) -> None:
        self.document.fit_to_view()

    def set_playing(self, playing: bool):
        self._playing = bool(playing)
        self.equalizer.set_active(self._playing)

    def set_mix_state(self, vocal: bool, rhythm: bool, can_vocal: bool, can_rhythm: bool):
        for button, value, available, label in (
            (self.vocal_button, vocal, can_vocal, "Vocal"),
            (self.rhythm_button, rhythm, can_rhythm, "Rhythm"),
        ):
            button.blockSignals(True)
            button.setChecked(value)
            button.setText(f"{label}: {'On' if value else 'Off'}")
            button.setEnabled(available)
            button.blockSignals(False)

    def set_stem_state(self, name: str, enabled: bool) -> None:
        button = self.stem_buttons.get(name)
        if button is None:
            return
        self.stem_controls.set_state(name, enabled)
        self._stem_state[name] = enabled

    def set_song(self, result: dict):
        song_key = result.get("song_id") or result.get("audio")
        if song_key != self._stem_song_key:
            self._stem_state = {name: name != "vocals" for name in self.stem_buttons}
            self._stem_song_key = song_key
        stems = result.get("stems") or {}
        self.stem_controls.set_stems(stems)
        for name in self.stem_buttons:
            self.set_stem_state(name, self._stem_state.get(name, name != "vocals"))
        self.result = result
        title = result.get("title", "Song")
        self.setWindowTitle(f"{title} — Chords & Lyrics")
        self.title.setText(title)
        analysis = result.get("analysis", {})
        lyrics = result.get("lyrics", {})
        if lyrics.get("status") == "linked":
            # Web sheets are shown still and fitted; user can opt in to follow later.
            self.follow.setChecked(False)
        self.rows, self.events, timing = sheet_timeline(analysis, lyrics)
        self._starts = [line["start"] for line in self.rows]
        self._event_starts = [event["start"] for event in self.events]
        self._last_row = self._last_ai = -1
        bpm = analysis.get("bpm")
        tempo = f"{bpm:.1f}" if bpm else "—"
        status = {
            "none": "Link မထည့်ထားပါ။ AI chords ပဲ ပြထားပါတယ်။",
            "timestamps": "Lyrics timing: imported timestamps",
            "estimated": "Sheet timing: ခန့်မှန်းထားပါတယ်။ စာကြောင်းရွေးပြီး sync ချနိုင်ပါတယ်။",
            "manual": "Sheet timing: ကိုယ်တိုင် sync ချထားသောအချိန်များကြား ခန့်မှန်းထားပါတယ်။",
        }[timing]
        source = lyrics.get("source_url", "") if self.rows else ""
        self.info.setText(
            f"Key: {analysis.get('key', '—')}    BPM: {tempo}\n{status}"
            + (f"\n{source}" if source else "")
        )
        self.document.setVisible(bool(self.rows))
        self.sheet_current_panel.setVisible(bool(self.events))
        self.sync_panel.setVisible(bool(self.rows) and timing != "timestamps")
        self.line_select.clear()
        paragraphs = []
        for index, line in enumerate(self.rows):
            self.line_select.addItem(f"{index + 1}. {line['text'][:60]}" or f"Line {index + 1}")
            timestamp = (
                f'<a name="row-{index}" href="seek:{line["start"]}">{clock(line["start"])}</a>'
            )
            line_events = [
                (number, event)
                for number, event in enumerate(self.events)
                if event["line"] == index
            ]
            if not line_events:
                text = html.escape(line["text"]) or "&nbsp;"
                paragraphs.append(f"<p>{timestamp} {text}</p>")
                continue
            cells = []
            if line_events[0][1]["offset"]:
                cells.append(("&nbsp;", html.escape(line["text"][: line_events[0][1]["offset"]])))
            for position, (number, event) in enumerate(line_events):
                end = (
                    line_events[position + 1][1]["offset"]
                    if position + 1 < len(line_events)
                    else len(line["text"])
                )
                label = html.escape(event["label"])
                chord = f'<a name="chord-{number}" href="seek:{event["start"]}"><b>{label}</b></a>'
                text = (
                    html.escape(line["text"][event["offset"] : end]).replace(" ", "&nbsp;")
                    or "&nbsp;"
                )
                cells.append((chord, text))
            table = '<table cellspacing="0" cellpadding="3"><tr>'
            table += f'<td rowspan="2">{timestamp}</td>'
            table += "".join(f"<td>{chord}</td>" for chord, _ in cells) + "</tr><tr>"
            table += "".join(f"<td>{text}</td>" for _, text in cells) + "</tr></table>"
            paragraphs.append(table)
        self.document.setHtml("<html><body>" + "".join(paragraphs) + "</body></html>")
        self._anchors = anchors(self.document)
        for index, line in enumerate(self.rows):
            self._resize_anchor(self._anchors, f"row-{index}", clock(line["start"]))
        for index, event in enumerate(self.events):
            self._resize_anchor(self._anchors, f"chord-{index}", event["label"])
        ai_parts = ["<h3>AI chords</h3>"]
        for index, chord in enumerate(analysis.get("chords", [])):
            ai_parts.append(
                f'<p>{clock(chord["start"])} <a name="ai-{index}" href="seek:{chord["start"]}">'
                f"<b>{html.escape(chord['label'])}</b></a> → {clock(chord['end'])}</p>"
            )
        self.ai_document.setHtml("".join(ai_parts))
        self._ai_anchors = anchors(self.ai_document)
        for index, chord in enumerate(analysis.get("chords", [])):
            self._resize_anchor(self._ai_anchors, f"ai-{index}", chord["label"])
        self.position_changed(0)
        if self.document.isVisible():
            QTimer.singleShot(0, self.document.recalculate)

    @staticmethod
    def _resize_anchor(mapping, name, text):
        if name in mapping:
            # Qt attaches a named anchor to the first UTF-16 character of a link.
            mapping[name] = (mapping[name][0], len(text.encode("utf-16-le")) // 2)

    def position_changed(self, milliseconds: int):
        seconds = milliseconds / 1000
        chords = self.result.get("analysis", {}).get("chords", [])
        ai_index = next(
            (
                index
                for index, chord in enumerate(chords)
                if chord["start"] <= seconds < chord["end"]
            ),
            -1,
        )
        self.current.set_chord(chords[ai_index]["label"] if ai_index >= 0 else "—")
        highlight(
            self.ai_document,
            [self._ai_anchors[f"ai-{ai_index}"]] if f"ai-{ai_index}" in self._ai_anchors else [],
        )
        if ai_index != self._last_ai and self.follow.isChecked():
            self.ai_document.scrollToAnchor(f"ai-{ai_index}")
        self._last_ai = ai_index
        event_index = bisect_right(self._event_starts, seconds) - 1
        active_event = (
            self.events[event_index]
            if 0 <= event_index < len(self.events) and seconds < self.events[event_index]["end"]
            else None
        )
        self.source_current.set_chord(active_event["label"] if active_event else "—")
        row = bisect_right(self._starts, seconds) - 1
        if 0 <= row < len(self.rows) and seconds < self.rows[row]["end"]:
            ranges = [self._anchors[f"row-{row}"]] if f"row-{row}" in self._anchors else []
            if active_event and f"chord-{event_index}" in self._anchors:
                ranges.append(self._anchors[f"chord-{event_index}"])
            highlight(self.document, ranges)
            if row != self._last_row and self.follow.isChecked():
                self.document.scrollToAnchor(f"row-{row}")
            self._last_row = row
        else:
            highlight(self.document, [])

    def _seek(self, url):
        if url.scheme() == "seek":
            try:
                import math

                seconds = float(url.path())
                if math.isfinite(seconds) and seconds >= 0:
                    self.seek_requested.emit(int(seconds * 1000))
            except ValueError:
                pass

    def _load_lyrics(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Load full song lyrics", "", "Lyrics (*.txt *.lrc)"
        )
        if filename:
            from pathlib import Path

            try:
                text = Path(filename).read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as error:
                QMessageBox.warning(self, "Lyrics", f"Cannot read lyrics: {error}")
                return
            self.lyrics_imported.emit(
                parse_lyrics(text, self.result.get("analysis", {}).get("duration", 0))
            )

    def closeEvent(self, event):
        self.equalizer.set_active(False)
        self.closed.emit()
        event.accept()
