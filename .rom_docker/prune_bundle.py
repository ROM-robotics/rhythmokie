"""Remove non-runtime files collected by PyInstaller to keep packaged apps smaller."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

PYSIDE6_UNUSED_LIB_GLOBS = (
    "Qt/lib/libQt6WebEngine*.so*",
    "Qt/lib/libQt6Designer*.so*",
    "Qt/lib/libQt63D*.so*",
    "Qt/lib/libQt6Charts*.so*",
    "Qt/lib/libQt6Graphs*.so*",
    "Qt/lib/libQt6DataVisualization*.so*",
    "Qt/lib/libQt6Pdf*.so*",
    "Qt/lib/libQt6Labs*.so*",
    "Qt/lib/libQt6ShaderTools*.so*",
    "Qt/lib/libQt6Spatial*.so*",
    "Qt/lib/libQt6Location*.so*",
    "Qt/lib/libQt6Positioning*.so*",
    "Qt/lib/libQt6Sensors*.so*",
    "Qt/lib/libQt6Serial*.so*",
    "Qt/lib/libQt6Bluetooth*.so*",
    "Qt/lib/libQt6Nfc*.so*",
    "Qt/lib/libQt6RemoteObjects*.so*",
    "Qt/lib/libQt6Scxml*.so*",
    "Qt/lib/libQt6StateMachine*.so*",
    "Qt/lib/libQt6Test*.so*",
    "Qt/lib/libQt6Help*.so*",
    "Qt/lib/libQt6UiTools*.so*",
    "Qt/lib/libQt6HttpServer*.so*",
    "Qt/lib/libQt6WebSockets*.so*",
    "Qt/lib/libQt6WebChannel*.so*",
    "Qt/lib/libQt6CanvasPainter*.so*",
    "Qt/lib/libQt6Lottie*.so*",
    "Qt/lib/libQt6VirtualKeyboard*.so*",
    "Qt/lib/libQt6Core5Compat*.so*",
)
PYSIDE6_UNUSED_WRAPPER_GLOBS = (
    "QtWebEngine*.abi3.so",
    "QtWebEngine*.so",
    "QtQuick*.abi3.so",
    "QtQml*.abi3.so",
    "Qt3D*.abi3.so",
    "QtCharts*.abi3.so",
    "QtGraphs*.abi3.so",
    "QtDesigner*.abi3.so",
    "QtDataVisualization*.abi3.so",
    "QtPdf*.abi3.so",
    "QtLabs*.abi3.so",
    "QtSpatialAudio*.abi3.so",
    "QtLocation*.abi3.so",
    "QtPositioning*.abi3.so",
    "QtSensors*.abi3.so",
    "QtSerial*.abi3.so",
    "QtBluetooth*.abi3.so",
    "QtNfc*.abi3.so",
    "QtRemoteObjects*.abi3.so",
    "QtScxml*.abi3.so",
    "QtStateMachine*.abi3.so",
    "QtTest*.abi3.so",
    "QtHelp*.abi3.so",
    "QtUiTools*.abi3.so",
    "QtHttpServer*.abi3.so",
    "QtWebSockets*.abi3.so",
    "QtWebChannel*.abi3.so",
    "QtCanvasPainter*.abi3.so",
    "QtLottie*.abi3.so",
    "QtVirtualKeyboard*.abi3.so",
    "QtCore5Compat*.abi3.so",
)
PYSIDE6_UNUSED_PATHS = (
    "Qt/translations",
    "Qt/qml",
    "Qt/resources",
    "Qt/plugins/assetimporters",
    "Qt/plugins/sceneparsers",
    "Qt/plugins/sqldrivers",
    "Qt/plugins/renderers",
    "Qt/plugins/qmltooling",
    "Qt/plugins/geoservices",
    "Qt/plugins/position",
    "Qt/plugins/sensors",
    "Qt/plugins/printsupport",
    "Qt/plugins/imageformats/libqpdf.so",
    "Qt/libexec/QtWebEngineProcess",
    "Qt/libexec/qmltyperegistrar",
    "Qt/libexec/qmlimportscanner",
    "Qt/libexec/qmlcachegen",
    "Qt/libexec/uic",
    "Qt/libexec/rcc",
    "assistant",
    "designer",
    "linguist",
    "lupdate",
    "qmlformat",
    "qmlls",
)



def _remove(path: Path) -> int:
    if not path.exists() and not path.is_symlink():
        return 0
    if path.is_symlink() or path.is_file():
        size = path.stat().st_size
        path.unlink(missing_ok=True)
        return size
    total = 0
    for child in path.rglob("*"):
        if child.is_file() and not child.is_symlink():
            try:
                total += child.stat().st_size
            except OSError:
                pass
    shutil.rmtree(path, ignore_errors=True)
    return total


def prune_bundle(internal: Path) -> int:
    """Delete headers, test suites and unused Triton files; keep runtime libraries."""
    if not internal.is_dir():
        raise ValueError(f"PyInstaller _internal directory was not found: {internal}")
    candidates: list[Path] = [internal / "triton", internal / "torch" / "include"]
    nvidia_root = internal / "nvidia"
    if nvidia_root.is_dir():
        candidates.extend(sorted(nvidia_root.glob("*/include")))
        # cuSOLVER is only loaded for CUDA torch.linalg operations, not inference.
        candidates.append(nvidia_root / "cusolver")
    pyside6 = internal / "PySide6"
    if pyside6.is_dir():
        for pattern in PYSIDE6_UNUSED_LIB_GLOBS:
            candidates.extend(sorted((pyside6).glob(pattern)))
        for pattern in PYSIDE6_UNUSED_WRAPPER_GLOBS:
            candidates.extend(sorted(pyside6.glob(pattern)))
        candidates.extend(pyside6 / relative for relative in PYSIDE6_UNUSED_PATHS)
    for path in sorted(internal.rglob("*")):
        if not path.is_dir():
            continue
        if path.name not in {"tests", "test"}:
            continue
        # Never remove the runtime torch.testing package; torch imports it at startup.
        relative = path.relative_to(internal).as_posix()
        if relative == "torch/testing" or relative.startswith("torch/testing/"):
            continue
        candidates.append(path)
    freed = 0
    for path in candidates:
        freed += _remove(path)
    return freed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("internal", type=Path, help="Path to PyInstaller _internal directory")
    args = parser.parse_args()
    freed = prune_bundle(args.internal.resolve())
    print(f"Pruned non-runtime bundle files: {freed / (1024 * 1024):.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
