from PySide6.QtWidgets import QApplication

from rhythmokie.ui.library_panel import LibraryPanel
from rhythmokie.ui.queue import QueueController


def test_locked_library_panel_explains_lock_and_recovers_after_other_window_closes(tmp_path):
    app = QApplication.instance() or QApplication([])
    first = QueueController(tmp_path)
    panel = LibraryPanel(tmp_path, lambda: ("spleeter-2stems", "cpu"))
    try:
        assert panel.controller is None
        assert not panel.add_button.isEnabled()
        assert not panel.urls.isEnabled()
        assert "already open" in panel.counts.text()

        first.close()
        panel._retry_locked_library()
        app.processEvents()
        assert panel.controller is not None
        assert panel.add_button.isEnabled()
        assert panel.urls.isEnabled()
        assert not panel._retry_timer.isActive()
    finally:
        if panel.controller is not None:
            panel.controller.close()
        panel.deleteLater()
        app.processEvents()
