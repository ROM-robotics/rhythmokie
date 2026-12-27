import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP_SVG = ROOT / ".rom_docker/rhythmokie.svg"
DESKTOP_PNG = ROOT / ".rom_docker/rhythmokie.png"
WINDOWS_ICO = ROOT / ".rom_docker/rhythmokie.ico"
RUNTIME_PNG = ROOT / "src/rhythmokie/resources/rhythmokie.png"
IOS_ICON = (
    ROOT
    / "apple/RhythmokiePad/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png"
)
ANDROID_SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def _png_info(path: Path) -> tuple[int, int, int]:
    data = path.read_bytes()[:26]
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    return width, height, data[25]


def test_desktop_icon_assets_share_one_source_and_runtime_copy():
    svg = DESKTOP_SVG.read_text(encoding="utf-8")
    for color in ("#E8E9F4", "#FC532B", "#8A8A8A"):
        assert color in svg
    assert _png_info(DESKTOP_PNG) == (256, 256, 6)
    assert DESKTOP_PNG.read_bytes() == RUNTIME_PNG.read_bytes()
    main = (ROOT / "src/rhythmokie/__main__.py").read_text(encoding="utf-8")
    assert "setWindowIcon" in main
    assert '"rhythmokie.png"' in main


def test_windows_ico_is_multi_resolution_png_ico():
    data = WINDOWS_ICO.read_bytes()
    reserved, image_type, count = struct.unpack_from("<HHH", data, 0)
    assert (reserved, image_type) == (0, 1)
    assert count == 7
    sizes = []
    for index in range(count):
        width, height, colors, reserved, planes, bits, length, offset = struct.unpack_from(
            "<BBBBHHII", data, 6 + index * 16
        )
        assert colors == 0 and reserved == 0 and bits == 32
        assert planes == 1
        frame = data[offset : offset + length]
        assert frame[:8] == b"\x89PNG\r\n\x1a\n"
        png_width, png_height = struct.unpack(">II", frame[16:24])
        expected = width or 256
        assert (png_width, png_height) == (expected, expected)
        assert height in (width, 0)
        sizes.append(expected)
    assert sizes == [16, 24, 32, 48, 64, 128, 256]


def test_ios_and_android_icons_use_desktop_artwork_and_required_formats():
    assert _png_info(IOS_ICON) == (1024, 1024, 2)
    contents = json.loads((IOS_ICON.parent / "Contents.json").read_text(encoding="utf-8"))
    assert contents["images"] == [
        {
            "filename": "AppIcon-1024.png",
            "idiom": "universal",
            "platform": "ios",
            "size": "1024x1024",
        }
    ]
    for density, size in ANDROID_SIZES.items():
        path = ROOT / f"android_client_app/app/src/main/res/mipmap-{density}/ic_launcher.png"
        assert _png_info(path) == (size, size, 6)
    foreground = (
        ROOT / "android_client_app/app/src/main/res/drawable/ic_launcher_foreground.xml"
    ).read_text(encoding="utf-8")
    colors = (
        ROOT / "android_client_app/app/src/main/res/values/colors.xml"
    ).read_text(encoding="utf-8")
    assert "#FC532B" in foreground and "#8A8A8A" in foreground
    assert 'name="ic_launcher_background">#E8E9F4<' in colors
    android_manifest = (
        ROOT / "android_client_app/app/src/main/AndroidManifest.xml"
    ).read_text(encoding="utf-8")
    assert 'android:icon="@mipmap/ic_launcher"' in android_manifest


def test_build_scripts_embed_the_same_icon_in_windows_and_linux_packages():
    windows_build = (ROOT / "scripts/build_windows.py").read_text(encoding="utf-8")
    assert 'source / ".rom_docker" / "rhythmokie.ico"' in windows_build
    assert '"--icon"' in windows_build
    assert '"src/rhythmokie/resources/rhythmokie.png"' in windows_build
    assert 'rhythmokie/resources"' in windows_build
    linux_build = (ROOT / ".rom_docker/build_app.sh").read_text(encoding="utf-8")
    assert '"$source_root/.rom_docker/rhythmokie.png" "$appdir/rhythmokie.png"' in linux_build
    assert "hicolor/256x256/apps/rhythmokie.png" in linux_build
    assert "make_icon.py" not in linux_build
    sync = (ROOT / "scripts/sync_icons.py").read_text(encoding="utf-8")
    for target in (
        '".rom_docker" / "rhythmokie.png"',
        '".rom_docker" / "rhythmokie.ico"',
        '"src" / "rhythmokie" / "resources" / "rhythmokie.png"',
        '"AppIcon-1024.png"',
        "mipmap-mdpi/ic_launcher.png",
    ):
        assert target in sync
