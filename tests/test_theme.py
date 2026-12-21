from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from rhythmokie.ui.main_window import MainWindow
from rhythmokie.ui.theme import COLORS


def test_profile_two_is_shared_by_windows_and_dialogs(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(library_root=tmp_path / "library")
    dialog = QDialog(window)
    message = QMessageBox(window)
    for widget in (window, dialog, message):
        widget.ensurePolished()
        assert (
            widget.palette().color(QPalette.ColorRole.Window).name().upper() == COLORS["background"]
        )
        assert (
            widget.palette().color(QPalette.ColorRole.WindowText).name().upper()
            == COLORS["foreground"]
        )
    assert app.testAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    assert COLORS["button_primary"] in app.styleSheet()
    assert app.property("rhythmokieColorProfile") == 2
    window.close()
