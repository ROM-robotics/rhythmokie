"""About tab: compact Rhythmokie usage guide and planned hardware mixer notes."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

SECTIONS = [
    (
        "1 · Library နဲ့ Queue",
        "Default library ~/Music/Rhythmokie/library။ Choose folder နဲ့ပြောင်းပြီး "
        "YouTube links → Add to queue → Start / Resume။ Pause/Cancel/Retry/Skip ပါ။",
    ),
    (
        "2 · Local audio",
        "Local audio tools: Open song → Export folder → Prepare song။ Percentage ကို "
        "progress bar/status မှာပြပြီး equalizer visualizer ပါ။ Queue တစ်ကြိမ်တစ်ပုဒ်။",
    ),
    (
        "3 · Lyrics / chords",
        "StudioMaj7/Chordie link → Load chords / lyrics။ Fit / Ctrl+0 အငြိမ်ပြ၊ "
        "Ctrl+wheel/pinch zoom scroll။ စာကြောင်း sync နဲ့ TXT/LRC Load lyrics ပါ။",
    ),
    (
        "4 · Playback / stems",
        "Play/Pause၊ Stop၊ Space၊ seek။ Spleeter 2stems = Vocals/Instrumental; XLANCE "
        "MSR = stems 8 + Other/Remainder။ Toggle ချိန် playback မရပ်။",
    ),
    (
        "5 · CPU/GPU models / Support",
        "Default Spleeter 2stems = CPU ONNX။ XLANCE MSR Multi-track/Vocals-only ကို Support "
        "tab က GPU Support Pack (models 8 + CUDA) download/checksum ပြီးမှ ရွေးပါ။",
    ),
    (
        "6 · Audio Output",
        "Audio Output: Output 1/2 ရွေးပြီး Headphone + Speaker တစ်ပြိုင်တည်း။ Device "
        "တစ်ခုချင်းစီ Vol + Master volume၊ QSettings မှတ်ထားပါတယ်။",
    ),
    (
        "7 · WiFi Stream / Android",
        "WiFi Stream: HTTP+SSE JSON၊ default ON၊ port 8765။ IP/port/protocol/QR ပြပြီး "
        "Kotlin Android client က QR scan ဖတ်ကာ realtime lyrics/chords ကြည့်ပါ။",
    ),
    (
        "8 · Backup / privacy",
        "Data backup/Restore backup = library + audio + lyrics/chords/sync ZIP။ User "
        "data/model cache ကို bundle မထည့်ဘဲ offline ပြန်ဖွင့်ပါ။",
    ),
    (
        "9 · Build / packaging",
        "Ubuntu 22.04/26.04 Docker → AppImage; native Windows → portable ZIP။ Base "
        "AppImage မှာ Spleeter CPU (~78.6 MB)၊ XLANCE/CUDA ကို GPU Support Pack နဲ့ထည့်ပါ။",
    ),
    (
        "10 · Future hardware mixer / recording",
        "နောင်ကျရင် USB/multichannel input ကို mixer channel (gain/mute/solo/pan) ထည့်ပြီး "
        "master bus ကနေ WAV recording လုပ်နိုင်မယ့် architecture စီစဉ်ထားပါတယ်။",
    ),
]


class AboutTab(QWidget):
    """In-app manual: creator, features, workflow and future mixer roadmap."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 4)
        layout.setSpacing(4)
        title = QLabel("About Rhythmokie · သီချင်းဆိုဖို့ အသုံးပြုနည်း")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(title)
        company = QLabel("Created by R O M  D Y N A M I C S  Co.,Ltd")
        company.setObjectName("aboutCompany")
        company.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        company.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(company)
        intro = QLabel(
            "Local vocal/instrument separation + chord/lyrics practice studio; "
            "audio ကို server မတင် user computer ပေါ်မှာပဲ သိမ်းပါတယ်။"
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("font-size: 11px;")
        layout.addWidget(intro)

        self.cards_layout = QGridLayout()
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(4)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._cards: list[tuple[QFrame, QLabel, QLabel]] = []
        for heading, body in SECTIONS:
            card = QFrame()
            card.setObjectName("card")
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(8, 4, 8, 4)
            card_layout.setSpacing(2)
            title_label = QLabel(heading)
            title_label.setStyleSheet("font-size: 11px; font-weight: 700;")
            title_label.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
            )
            card_layout.addWidget(title_label)
            body_label = QLabel(body)
            body_label.setWordWrap(True)
            body_label.setStyleSheet("font-size: 11px;")
            body_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            body_label.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
            )
            card_layout.addWidget(body_label)
            self._cards.append((card, title_label, body_label))
        layout.addLayout(self.cards_layout)
        layout.addStretch(1)
        self._columns = 0
        self._layout_width = 0
        self.relayout_for_width(1180)

    def _card_heights(self, inner_width: int) -> list[tuple[int, int]]:
        heights = []
        for _card, title_label, body_label in self._cards:
            title_label.ensurePolished()
            body_label.ensurePolished()
            title_height = max(
                title_label.fontMetrics()
                .boundingRect(
                    0,
                    0,
                    inner_width,
                    10000,
                    int(Qt.TextFlag.TextWordWrap),
                    title_label.text(),
                )
                .height(),
                title_label.fontMetrics().height(),
            )
            body_height = max(
                body_label.fontMetrics()
                .boundingRect(
                    0,
                    0,
                    inner_width,
                    10000,
                    int(Qt.TextFlag.TextWordWrap),
                    body_label.text(),
                )
                .height(),
                body_label.fontMetrics().height(),
            )
            heights.append((title_height + 4, body_height + 10))
        return heights

    def relayout_for_width(self, width: int) -> None:
        width = max(900, int(width))
        columns = 5
        if columns == self._columns and width == self._layout_width:
            return
        self._columns = columns
        self._layout_width = width
        spacing = self.cards_layout.spacing()
        usable = max(240, width - 24)
        card_width = max(120, (usable - spacing * (columns - 1)) // columns)
        inner_width = max(90, card_width - 22)
        heights = self._card_heights(inner_width)
        for (card, title_label, body_label), (title_h, body_h) in zip(
            self._cards, heights
        ):
            title_label.setFixedHeight(title_h)
            body_label.setFixedHeight(body_h)
            card.setFixedHeight(title_h + body_h + 10)
            self.cards_layout.removeWidget(card)
        for index, (card, _title, _body) in enumerate(self._cards):
            self.cards_layout.addWidget(
                card,
                index // columns,
                index % columns,
                Qt.AlignmentFlag.AlignTop,
            )
        for column in range(5):
            self.cards_layout.setColumnStretch(column, int(column < columns))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.relayout_for_width(self.width())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.relayout_for_width(self.width())
