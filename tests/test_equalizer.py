from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from rhythmokie.ui.equalizer import EqualizerWidget
from rhythmokie.ui.theme import COLORS


def test_equalizer_bars_render_white_in_active_and_inactive_states():
    app = QApplication.instance() or QApplication([])
    assert COLORS["equalizer_bar"] == "#FFFFFF"
    widget = EqualizerWidget()
    widget.show()
    app.processEvents()
    for active in (False, True):
        widget.set_active(active)
        app.processEvents()
        image = QImage(widget.size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        widget.render(image)
        opaque = [
            QColor(image.pixel(x, y))
            for x in range(image.width())
            for y in range(image.height())
            if QColor(image.pixel(x, y)).alpha() == 255
        ]
        assert opaque
        assert "#FFFFFF" in {color.name().upper() for color in opaque}
        assert all(
            color.red() == color.green() == color.blue() for color in opaque
        )
    widget.close()
    widget.deleteLater()
    app.processEvents()
