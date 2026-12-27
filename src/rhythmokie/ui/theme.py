"""Shared color profile 2 for every window, control and Qt dialog."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPalette
from PySide6.QtWidgets import QApplication, QWidget

COLORS = {
    "background": "#E8E9F4",
    "background_gradient_start": "#F6391E",
    "background_gradient_end": "#D8246A",
    "surface": "#FDFBFC",
    "surface_alt": "#FEFEFE",
    "foreground": "#242220",
    "foreground_muted": "#8A8A8A",
    "button_primary": "#FC532B",
    "button_primary_foreground": "#FFFFFF",
    "indicator_active": "#FC532B",
    "indicator_inactive": "#C6C6C6",
    "equalizer_bar": "#FFFFFF",
    "button_primary_hover": "#E64722",
    "button_primary_pressed": "#CC3D1C",
    "button_secondary": "#E8E9F4",
    "button_secondary_foreground": "#242220",
    "button_secondary_hover": "#DADCEB",
    "button_disabled": "#E0E0E0",
    "button_disabled_foreground": "#767676",
}

STYLE = """
QWidget { color: @foreground; font-size: 14px; }
QMainWindow, QDialog { background: @background; }
QLabel { background: transparent; }
QLabel#title, QLabel#sheetTitle { color: @button_primary_foreground; font-weight: 700; }
QLabel#title { font-size: 24px; }
QLabel#muted { color: @foreground_muted; }
QLabel[headerLabel="true"] { color: @button_primary_foreground; }
QLabel#currentChord { color: @indicator_active; font-weight: 700; }
QFrame#card, QWidget#card { background: @surface; border: 1px solid @indicator_inactive;
                          border-radius: 14px; }
QPushButton { background: @button_secondary; color: @button_secondary_foreground;
              border: 1px solid @indicator_inactive; border-radius: 8px; padding: 6px 12px; }
QPushButton:hover { background: @button_secondary_hover; }
QPushButton:pressed { background: @indicator_inactive; }
QPushButton#primary, QPushButton:checked, QPushButton:default {
    background: @button_primary; color: @button_primary_foreground;
    border-color: @button_primary; font-weight: 700;
}
QPushButton#primary:hover, QPushButton:checked:hover, QPushButton:default:hover {
    background: @button_primary_hover; border-color: @button_primary_hover;
}
QPushButton#primary:pressed, QPushButton:checked:pressed, QPushButton:default:pressed {
    background: @button_primary_pressed; border-color: @button_primary_pressed;
}
QPushButton:disabled, QPushButton#primary:disabled, QPushButton:checked:disabled {
    background: @button_disabled; color: @button_disabled_foreground;
    border-color: @button_disabled;
}
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QComboBox, QSpinBox, QDoubleSpinBox {
    background: @surface_alt; color: @foreground; border: 1px solid @indicator_inactive;
    border-radius: 6px; padding: 5px 7px; selection-background-color: @button_primary;
    selection-color: @button_primary_foreground;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QComboBox:focus {
    border-color: @indicator_active;
}
QLineEdit:disabled, QComboBox:disabled {
    background: @button_disabled; color: @button_disabled_foreground;
}
QComboBox::drop-down { border: 0; width: 24px; }
QAbstractItemView { background: @surface_alt; color: @foreground;
    alternate-background-color: @surface; selection-background-color: @button_secondary_hover;
    selection-color: @foreground; outline: none; }
QTableWidget { border: 1px solid @indicator_inactive; gridline-color: @background; }
QTableWidget::item { padding: 3px; }
QTableWidget::item:selected { background: @button_secondary_hover; color: @foreground; }
QHeaderView::section { background: @background; color: @foreground;
                       border: 0; padding: 6px; font-weight: 600; }
QTableCornerButton::section { background: @background; border: 0; }
QTabWidget::pane { background: @surface; border: 1px solid @indicator_inactive;
                   border-radius: 12px; top: -1px; }
QTabBar::tab { background: @button_secondary; color: @foreground;
              border: 1px solid @indicator_inactive; padding: 7px 13px;
              border-top-left-radius: 7px; border-top-right-radius: 7px; margin-right: 3px; }
QTabBar::tab:selected { background: @surface; border-bottom: 3px solid @indicator_active; }
QTabBar::tab:hover { background: @button_secondary_hover; }
QProgressBar { background: @button_disabled; color: @foreground;
               border: 1px solid @indicator_inactive; border-radius: 5px; text-align: center; }
QProgressBar::chunk { background: @indicator_active; border-radius: 4px; }
QSlider::groove:horizontal { height: 6px; background: @indicator_inactive; border-radius: 3px; }
QSlider::sub-page:horizontal { background: @indicator_active; border-radius: 3px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0;
                            background: @indicator_active; border-radius: 7px; }
QSlider::handle:horizontal:hover { background: @button_primary_hover; }
QSlider::handle:horizontal:disabled { background: @button_disabled; }
QScrollBar:vertical { background: @background; width: 12px; margin: 0; border: 0; }
QScrollBar::handle:vertical { background: @indicator_inactive; min-height: 28px;
                             border-radius: 5px; }
QScrollBar:horizontal { background: @background; height: 12px; margin: 0; border: 0; }
QScrollBar::handle:horizontal { background: @indicator_inactive; min-width: 28px;
                               border-radius: 5px; }
QScrollBar::handle:hover { background: @button_primary; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QMenuBar, QMenu { background: @surface; color: @foreground; }
QMenuBar::item { background: transparent; padding: 7px 12px; }
QMenuBar::item:selected, QMenu::item:selected { background: @button_secondary_hover; }
QMenu { border: 1px solid @indicator_inactive; padding: 5px; }
QMenu::item { padding: 7px 20px; }
QMenu::item:disabled { color: @button_disabled_foreground; }
QToolTip { background: @surface; color: @foreground;
           border: 1px solid @indicator_inactive; padding: 6px; }
QGroupBox { border: 1px solid @indicator_inactive; border-radius: 8px; margin-top: 9px; }
QCheckBox, QRadioButton { spacing: 6px; }
QCheckBox::indicator:checked, QRadioButton::indicator:checked { background: @indicator_active; }
"""
for _name in sorted(COLORS, key=len, reverse=True):
    STYLE = STYLE.replace(f"@{_name}", COLORS[_name])


def apply_theme(app: QApplication | None = None) -> None:
    app = app or QApplication.instance()
    if app is None or app.property("rhythmokieColorProfile") == 2:
        return
    app.setStyle("Fusion")
    app.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: "background",
        QPalette.ColorRole.WindowText: "foreground",
        QPalette.ColorRole.Base: "surface_alt",
        QPalette.ColorRole.AlternateBase: "surface",
        QPalette.ColorRole.Text: "foreground",
        QPalette.ColorRole.Button: "button_secondary",
        QPalette.ColorRole.ButtonText: "foreground",
        QPalette.ColorRole.Highlight: "indicator_active",
        QPalette.ColorRole.HighlightedText: "button_primary_foreground",
        QPalette.ColorRole.ToolTipBase: "surface",
        QPalette.ColorRole.ToolTipText: "foreground",
        QPalette.ColorRole.PlaceholderText: "foreground_muted",
        QPalette.ColorRole.Link: "button_primary",
        QPalette.ColorRole.LinkVisited: "button_primary_pressed",
    }
    for role, token in roles.items():
        palette.setColor(role, QColor(COLORS[token]))
    for role in (
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.WindowText,
    ):
        palette.setColor(
            QPalette.ColorGroup.Disabled, role, QColor(COLORS["button_disabled_foreground"])
        )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, QColor(COLORS["button_disabled"])
    )
    app.setPalette(palette)
    app.setStyleSheet(STYLE)
    app.setProperty("rhythmokieColorProfile", 2)


class ProfileBackground(QWidget):
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(COLORS["background"]))
        width = self.width()
        band = min(240, max(180, self.height() * 0.24))
        gradient = QLinearGradient(0, 0, width, 0)
        gradient.setColorAt(0, QColor(COLORS["background_gradient_start"]))
        gradient.setColorAt(1, QColor(COLORS["background_gradient_end"]))
        path = QPainterPath()
        path.moveTo(0, 0)
        path.lineTo(width, 0)
        path.lineTo(width, band)
        path.cubicTo(width * 0.7, band - 85, width * 0.3, band - 85, 0, band)
        path.closeSubpath()
        painter.fillPath(path, gradient)
