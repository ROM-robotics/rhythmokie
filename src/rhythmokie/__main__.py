import os
import sys
from pathlib import Path


def main() -> int:
    # Frozen applications re-execute this entry point for their processing worker.
    if getattr(sys, "frozen", False):
        bundle = Path(sys._MEIPASS)
        os.environ["PATH"] = str(bundle) + os.pathsep + os.environ.get("PATH", "")
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        from rhythmokie.worker import main as worker_main

        return worker_main()
    if sys.argv[1:2] == ["--version"]:
        from rhythmokie import __version__

        print(f"Rhythmokie {__version__}")
        return 0

    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication

    from rhythmokie.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setOrganizationName("Rhythmokie")
    app.setApplicationName("Rhythmokie")
    fonts = Path(__file__).parent / "resources" / "fonts"
    for font in fonts.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
