"""Small animated equalizer shown while a song is open or playing."""

import math

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from rhythmokie.ui.theme import COLORS


class EqualizerWidget(QWidget):
    """Compact five-bar visualizer; bars animate while playback is active."""

    def __init__(self, parent=None, bars: int = 5):
        super().__init__(parent)
        self.setObjectName("equalizer")
        self.setAccessibleName("Playback equalizer")
        self.setToolTip("Playback equalizer")
        self._bars = max(3, int(bars))
        self._phase = 0
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._advance)
        self.setFixedSize(max(48, self._bars * 10 + 8), 28)

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def phase(self) -> int:
        return self._phase

    def set_active(self, active: bool) -> None:
        active = bool(active)
        if active == self._active:
            if active and self.isVisible() and not self._timer.isActive():
                self._timer.start()
            return
        self._active = active
        if active:
            self._timer.start()
        else:
            self._timer.stop()
            self._phase = 0
        self.update()

    def _advance(self) -> None:
        self._phase = (self._phase + 1) % 120
        self.update()

    def bar_heights(self) -> list[float]:
        if not self._active:
            return [0.22 + 0.06 * (index % 3) for index in range(self._bars)]
        return [
            0.2
            + 0.8
            * abs(
                math.sin(self._phase * 0.6 + index * 0.95)
                * math.cos(self._phase * 0.23 + index * 0.5)
            )
            for index in range(self._bars)
        ]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        height = self.height()
        gap = 3.0
        bar_width = max(2.0, (width - 4.0 - gap * (self._bars - 1)) / self._bars)
        color = QColor(COLORS["indicator_active"] if self._active else COLORS["indicator_inactive"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        for index, level in enumerate(self.bar_heights()):
            x = 2.0 + index * (bar_width + gap)
            bar_height = max(3.0, level * (height - 6.0))
            y = height - 3.0 - bar_height
            painter.drawRoundedRect(QRectF(x, y, bar_width, bar_height), 2.0, 2.0)
        painter.end()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._active:
            self._timer.start()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)
