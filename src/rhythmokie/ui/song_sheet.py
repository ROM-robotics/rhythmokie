import html
from bisect import bisect_right

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.engine.lyrics import parse_lyrics
from rhythmokie.engine.sheet_alignment import sheet_rows as sheet_rows
from rhythmokie.engine.sheet_alignment import sheet_timeline
from rhythmokie.ui.chord_display import AnimatedChord
from rhythmokie.ui.theme import COLORS, ProfileBackground, apply_theme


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

    def __init__(self, result: dict, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        apply_theme()
        self.resize(1100, 850)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.result = result
        root = ProfileBackground()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 20, 28, 20)
        self.title = QLabel()
        self.title.setObjectName("sheetTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 23px; font-weight: 700;")
        layout.addWidget(self.title)
        controls = QHBoxLayout()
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
        columns = QHBoxLayout()
        self.document = self._browser()
        self.document.setStyleSheet("font-size: 19px; padding: 14px;")
        columns.addWidget(self.document, 3)
        self.ai_document = self._browser()
        self.ai_document.setStyleSheet("font-size: 17px; padding: 12px;")
        columns.addWidget(self.ai_document, 1)
        body.addLayout(columns, 1)
        self.follow = QCheckBox("Follow playback · လက်ရှိစာကြောင်းနောက် လိုက်ရန်")
        self.follow.setChecked(True)
        body.addWidget(self.follow)
        hint = QLabel("Space: Play/Pause · အချိန်/chord ကိုနှိပ်ပြီး သီချင်းရှေ့နောက် ရွှေ့နိုင်ပါတယ်")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        body.addWidget(hint)
        self.setCentralWidget(root)
        shortcut = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        shortcut.activated.connect(self.playback_requested)
        load = QAction("Load lyrics (.txt / .lrc)…", self)
        load.triggered.connect(self._load_lyrics)
        self.menuBar().addMenu("Lyrics").addAction(load)
        self.set_song(result)

    def _browser(self):
        browser = QTextBrowser()
        browser.document().setDefaultStyleSheet(
            f"a {{color: {COLORS['indicator_active']}; text-decoration: none;}}"
        )
        browser.setOpenLinks(False)
        browser.anchorClicked.connect(self._seek)
        return browser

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

    def set_song(self, result: dict):
        self.result = result
        title = result.get("title", "Song")
        self.setWindowTitle(f"{title} — Chords & Lyrics")
        self.title.setText(title)
        analysis = result.get("analysis", {})
        lyrics = result.get("lyrics", {})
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
                f'<p><a name="row-{index}" href="seek:{line["start"]}">'
                f"{clock(line['start'])}</a></p>"
            )
            line_events = [
                (number, event)
                for number, event in enumerate(self.events)
                if event["line"] == index
            ]
            if not line_events:
                text = html.escape(line["text"]) or "&nbsp;"
                paragraphs.append(timestamp + f"<p>{text}</p>")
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
            table += "".join(f"<td>{chord}</td>" for chord, _ in cells) + "</tr><tr>"
            table += "".join(f"<td>{text}</td>" for _, text in cells) + "</tr></table>"
            paragraphs.append(timestamp + table)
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
        self.closed.emit()
        event.accept()
