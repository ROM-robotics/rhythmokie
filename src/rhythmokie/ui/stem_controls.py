from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

STEM_GROUPS = (
    ("Vocals", (("vocals", "Vocals"),)),
    (
        "Melodic",
        (
            ("guitar", "Guitar"),
            ("keys", "Keys"),
            ("synthesizer", "Synth"),
            ("orchestra", "Orchestra"),
        ),
    ),
    (
        "Rhythm",
        (
            ("bass", "Bass"),
            ("drums", "Drums"),
            ("percussion", "Percussion"),
        ),
    ),
    (
        "Mix / remainder",
        (("other", "Other / remainder"), ("instrumental", "Instrumental")),
    ),
)


class StemControls(QWidget):
    stem_toggled = Signal(str, bool)

    def __init__(self, *, hint: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(2)
        self.hint = QLabel(hint)
        self.hint.setWordWrap(True)
        self.hint.setObjectName("muted")
        self.hint.setStyleSheet("font-size: 11px;")
        layout.addWidget(self.hint)
        self.hint.hide()

        self.group_layout = QGridLayout()
        self.group_layout.setHorizontalSpacing(6)
        self.group_layout.setVerticalSpacing(4)
        self.group_boxes: list[QGroupBox] = []
        self.buttons: dict[str, QPushButton] = {}
        self.labels: dict[str, str] = {}
        self._group_stems: list[set[str]] = []
        for title, stems in STEM_GROUPS:
            box = QGroupBox(title)
            box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
            grid = QGridLayout(box)
            grid.setContentsMargins(6, 6, 6, 4)
            grid.setHorizontalSpacing(4)
            grid.setVerticalSpacing(4)
            for index, (name, label) in enumerate(stems):
                button = QPushButton()
                button.setCheckable(True)
                button.setMinimumHeight(26)
                button.setMinimumWidth(0)
                button.setSizePolicy(
                    QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
                )
                button.setEnabled(False)
                button.setToolTip(f"Toggle the {label.lower()} stem in playback")
                button.toggled.connect(
                    lambda enabled, stem=name: self._toggled(stem, enabled)
                )
                self.buttons[name] = button
                self.labels[name] = label
                self._set_text(name, False)
                grid.addWidget(button, index // 2, index % 2)
            self.group_boxes.append(box)
            self._group_stems.append({name for name, _label in stems})
        layout.addLayout(self.group_layout)
        self._columns = 0
        self._relayout_groups()
        self.setVisible(False)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_groups()

    def _relayout_groups(self) -> None:
        width = self.width()
        columns = 4 if width >= 980 else 2 if width >= 600 else 1
        boxes = [box for box in self.group_boxes if not box.isHidden()]
        if columns == self._columns:
            return
        self._columns = columns
        for box in self.group_boxes:
            self.group_layout.removeWidget(box)
        for index, box in enumerate(boxes):
            self.group_layout.addWidget(box, index // columns, index % columns)
        for column in range(4):
            self.group_layout.setColumnStretch(column, int(column < columns))

    def _set_text(self, name: str, enabled: bool) -> None:
        self.buttons[name].setText(f"{self.labels[name]}: {'On' if enabled else 'Off'}")

    def _toggled(self, name: str, enabled: bool) -> None:
        self._set_text(name, enabled)
        self.stem_toggled.emit(name, enabled)

    def set_stems(self, stems: dict[str, str]) -> None:
        names = set(stems)
        self.setVisible(bool(names))
        for box, group_names in zip(self.group_boxes, self._group_stems):
            box.setVisible(bool(group_names & names))
        self._columns = 0
        self._relayout_groups()
        if "instrumental" in names:
            self.hint.setText("Vocal / Instrumental split · toggle stems during playback")
        else:
            self.hint.setText("Multi-track · toggle parts; Other / remainder completes the mix")
        for name, button in self.buttons.items():
            button.setEnabled(name in names)

    def set_state(self, name: str, enabled: bool) -> None:
        button = self.buttons.get(name)
        if button is None:
            return
        was_blocked = button.blockSignals(True)
        button.setChecked(enabled)
        self._set_text(name, enabled)
        button.blockSignals(was_blocked)
