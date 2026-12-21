"""A chord label that fades in on each playback chord change."""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel


class AnimatedChord(QLabel):
    def __init__(self, parent=None):
        super().__init__("—", parent)
        self.setObjectName("currentChord")
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.animation = QPropertyAnimation(self.effect, b"opacity", self)
        self.animation.setDuration(280)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def set_chord(self, label: str):
        if self.text() == label:
            return
        self.animation.stop()
        self.setText(label)
        self.animation.setStartValue(0.35)
        self.animation.setEndValue(1.0)
        self.animation.start()
