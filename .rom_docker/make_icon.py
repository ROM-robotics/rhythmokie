"""Render the repository's SVG icon into the PNG required by AppImage launchers."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication([])
renderer = QSvgRenderer(sys.argv[1])
if not renderer.isValid():
    raise SystemExit("Invalid application SVG icon")
image = QImage(256, 256, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
painter = QPainter(image)
renderer.render(painter)
painter.end()
target = Path(sys.argv[2])
if not image.save(str(target), "PNG"):
    raise SystemExit(f"Could not write {target}")
