"""Render every platform app icon from the single desktop SVG source.

Usage:
    python scripts/sync_icons.py          # regenerate all icon assets
    python scripts/sync_icons.py --check  # fail if any asset is out of sync
"""

from __future__ import annotations

import argparse
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SVG = ROOT / ".rom_docker" / "rhythmokie.svg"
DESKTOP_PNG = ROOT / ".rom_docker" / "rhythmokie.png"
WINDOWS_ICO = ROOT / ".rom_docker" / "rhythmokie.ico"
RUNTIME_PNG = ROOT / "src" / "rhythmokie" / "resources" / "rhythmokie.png"
IOS_ICON = (
    ROOT
    / "apple"
    / "RhythmokiePad"
    / "Resources"
    / "Assets.xcassets"
    / "AppIcon.appiconset"
    / "AppIcon-1024.png"
)
ANDROID_MIPMAPS = {
    "mdpi": (ROOT / "android_client_app/app/src/main/res/mipmap-mdpi/ic_launcher.png", 48),
    "hdpi": (ROOT / "android_client_app/app/src/main/res/mipmap-hdpi/ic_launcher.png", 72),
    "xhdpi": (ROOT / "android_client_app/app/src/main/res/mipmap-xhdpi/ic_launcher.png", 96),
    "xxhdpi": (
        ROOT / "android_client_app/app/src/main/res/mipmap-xxhdpi/ic_launcher.png",
        144,
    ),
    "xxxhdpi": (
        ROOT / "android_client_app/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png",
        192,
    ),
}
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
IOS_BACKGROUND = QColor("#E8E9F4")
IOS_SIZE = 1024


def _render(renderer: QSvgRenderer, size: int, *, opaque: bool) -> QImage:
    if opaque:
        image = QImage(size, size, QImage.Format.Format_RGB32)
        image.fill(IOS_BACKGROUND)
    else:
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    return image


def _png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("Could not open an image buffer.")
    try:
        if not image.save(buffer, "PNG"):
            raise RuntimeError("Could not encode icon as PNG.")
        return bytes(buffer.data())
    finally:
        buffer.close()


def _ico_bytes(frames: list[tuple[int, bytes]]) -> bytes:
    """Build a multi-resolution ICO with PNG-compressed frames."""
    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = len(header) + 16 * len(frames)
    entries = bytearray()
    payload = bytearray()
    for size, data in frames:
        dimension = 0 if size >= 256 else size
        entries += struct.pack(
            "<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(data), offset
        )
        payload += data
        offset += len(data)
    return header + bytes(entries) + bytes(payload)


def build_assets() -> dict[Path, bytes]:
    renderer = QSvgRenderer(QByteArray(SOURCE_SVG.read_bytes()))
    if not renderer.isValid():
        raise RuntimeError(f"Invalid application SVG icon: {SOURCE_SVG}")
    assets: dict[Path, bytes] = {}
    desktop = _png_bytes(_render(renderer, 256, opaque=False))
    assets[DESKTOP_PNG] = desktop
    assets[RUNTIME_PNG] = desktop
    assets[WINDOWS_ICO] = _ico_bytes(
        [(size, _png_bytes(_render(renderer, size, opaque=False))) for size in ICO_SIZES]
    )
    assets[IOS_ICON] = _png_bytes(_render(renderer, IOS_SIZE, opaque=True))
    for path, size in ANDROID_MIPMAPS.values():
        assets[path] = _png_bytes(_render(renderer, size, opaque=False))
    return assets


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify without writing")
    args = parser.parse_args()
    QGuiApplication(sys.argv[:1])
    assets = build_assets()
    stale = []
    for path, data in assets.items():
        if args.check:
            if not path.is_file() or path.read_bytes() != data:
                stale.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            print(f"Wrote {path.relative_to(ROOT)}")
    if stale:
        for path in stale:
            print(f"Out of sync: {path.relative_to(ROOT)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
