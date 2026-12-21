import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

PROJECT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "build_artifacts", PROJECT / ".rom_docker/artifacts.py"
)
artifacts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(artifacts)


@pytest.fixture
def builder(tmp_path):
    source, image_assets, downloads = (tmp_path / name for name in ("source", "image", "downloads"))
    for name in artifacts.INPUTS:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("dependency/model input\n")
    tools = image_assets / "tools"
    tools.mkdir(parents=True)
    for name in artifacts.APPIMAGE_TOOLS:
        (tools / name).write_bytes(b"tool fixture " + name.encode())
    artifacts.record(source, image_assets)
    return source, image_assets, downloads


def test_image_manifest_roundtrip(builder):
    source, image_assets, downloads = builder
    manifest = artifacts.verify(source, image_assets)
    assert manifest["schema"] == 1
    assert set(manifest["tools"]) == set(artifacts.APPIMAGE_TOOLS)


@pytest.mark.parametrize("name", ["pyproject.toml", ".rom_docker/models.json"])
def test_stale_image_fails_when_dependencies_or_models_change(builder, name):
    source, image_assets, downloads = builder
    (source / name).write_text("new requirements/model revision")
    with pytest.raises(ValueError, match="rebuild the Docker image"):
        artifacts.verify(source, image_assets)
    assert not downloads.exists()


def test_ui_source_changes_do_not_require_image_rebuild(builder):
    source, image_assets, downloads = builder
    module = source / "src/rhythmokie/ui/main_window.py"
    module.parent.mkdir(parents=True)
    module.write_text("changed application UI")
    artifacts.verify(source, image_assets)


def test_missing_and_corrupt_image_tools_are_rejected(builder):
    source, image_assets, downloads = builder
    target = image_assets / "tools" / artifacts.APPIMAGE_TOOLS[0]
    target.write_bytes(b"x" * target.stat().st_size)
    with pytest.raises(ValueError, match="Damaged tool"):
        artifacts.verify(source, image_assets)
    target.unlink()
    with pytest.raises(ValueError, match="Missing or incomplete"):
        artifacts.verify(source, image_assets)


def test_tool_cache_seed_reuses_verified_files_and_repairs_damage(builder):
    source, image_assets, downloads = builder
    artifacts.seed(source, image_assets, downloads)
    target = downloads / artifacts.APPIMAGE_TOOLS[0]
    original = target.read_bytes()
    modified = target.stat().st_mtime_ns
    artifacts.seed(source, image_assets, downloads)
    assert target.stat().st_mtime_ns == modified
    target.write_bytes(b"x" * len(original))
    artifacts.seed(source, image_assets, downloads)
    assert target.read_bytes() == original
    target.unlink()
    artifacts.seed(source, image_assets, downloads)
    assert target.read_bytes() == original
    assert target.stat().st_mode & 0o111
    assert json.loads((downloads / "appimage-tools.json").read_text())


def test_cache_preparation_uses_image_artifacts_without_download_or_install(builder):
    source, image_assets, downloads = builder
    helper = source / ".rom_docker/artifacts.py"
    helper.write_bytes((PROJECT / ".rom_docker/artifacts.py").read_bytes())
    result = subprocess.run(
        ["bash", str(PROJECT / ".rom_docker/prepare_artifacts.sh"), "appimage"],
        env={
            **os.environ,
            "RHYTHMOKIE_SOURCE_ROOT": str(source),
            "RHYTHMOKIE_IMAGE_ASSETS": str(image_assets),
            "RHYTHMOKIE_DOWNLOAD_ROOT": str(downloads),
            "RHYTHMOKIE_BUILDER_PYTHON": sys.executable,
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert "Seeded build artifact from Docker image" in result.stdout
    assert all((downloads / name).is_file() for name in artifacts.APPIMAGE_TOOLS)


def test_stale_image_stops_build_before_packaging(builder, tmp_path):
    source, image_assets, downloads = builder
    (source / "pyproject.toml").write_text("changed dependency inputs")
    (source / ".rom_docker/artifacts.py").write_bytes(
        (PROJECT / ".rom_docker/artifacts.py").read_bytes()
    )
    output = tmp_path / "build"
    result = subprocess.run(
        ["bash", str(PROJECT / ".rom_docker/build_app.sh"), "appimage"],
        env={
            **os.environ,
            "RHYTHMOKIE_SOURCE_ROOT": str(source),
            "RHYTHMOKIE_IMAGE_ASSETS": str(image_assets),
            "RHYTHMOKIE_DOWNLOAD_ROOT": str(downloads),
            "RHYTHMOKIE_BUILD_ROOT": str(output),
            "RHYTHMOKIE_BUILDER_PYTHON": sys.executable,
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 2
    assert "rebuild the Docker image" in result.stderr
    assert not output.exists()
    assert not downloads.exists()


def test_tool_download_error_page_is_rejected_before_image_manifest(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "build_tools", PROJECT / ".rom_docker/build_tools.py"
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    monkeypatch.setattr(
        helper.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"<html>proxy error</html>")
    )
    with pytest.raises(RuntimeError, match="not an ELF executable"):
        helper.prepare(tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.fixture
def tool_downloader(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "retry_build_tools", PROJECT / ".rom_docker/build_tools.py"
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    monkeypatch.setattr(helper.time, "sleep", lambda delay: None)
    return helper


def test_connection_reset_is_retried_and_published_atomically(
    tmp_path, monkeypatch, tool_downloader
):
    helper = tool_downloader
    calls = []
    content = b"\x7fELF complete executable fixture"

    def request(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise URLError(ConnectionResetError(104, "Connection reset by peer"))
        return io.BytesIO(content)

    monkeypatch.setattr(helper.urllib.request, "urlopen", request)
    name = "appimagetool-x86_64.AppImage"
    helper.prepare(tmp_path, [name])
    assert len(calls) == 2
    assert (tmp_path / name).read_bytes() == content
    assert (tmp_path / name).stat().st_mode & 0o111
    assert not list(tmp_path.glob("*.part"))


def test_truncated_response_is_retried_instead_of_accepting_elf_header(
    tmp_path, monkeypatch, tool_downloader
):
    helper = tool_downloader
    calls = []
    content = b"\x7fELF complete executable fixture"

    def request(*args, **kwargs):
        calls.append(True)
        response = io.BytesIO(content[:8] if len(calls) == 1 else content)
        response.headers = {"Content-Length": str(len(content))}
        return response

    monkeypatch.setattr(helper.urllib.request, "urlopen", request)
    target = tmp_path / "runtime-x86_64"
    helper.download("https://example.test/runtime", target)
    assert len(calls) == 2 and target.read_bytes() == content
    assert not list(tmp_path.glob("*.part"))


def test_exhausted_retries_keep_previous_tool_and_remove_partial_file(
    tmp_path, monkeypatch, tool_downloader
):
    helper = tool_downloader
    target = tmp_path / "runtime-x86_64"
    target.write_bytes(b"\x7fELF previous complete tool")
    calls = []

    def request(*args, **kwargs):
        calls.append(True)
        raise ConnectionResetError(104, "Connection reset by peer")

    monkeypatch.setattr(helper.urllib.request, "urlopen", request)
    with pytest.raises(RuntimeError, match="after 3 attempts"):
        helper.download("https://example.test/runtime", target, attempts=3)
    assert len(calls) == 3
    assert target.read_bytes() == b"\x7fELF previous complete tool"
    assert not list(tmp_path.glob("*.part"))


def test_permanent_http_error_does_not_repeat_downloads(tmp_path, monkeypatch, tool_downloader):
    helper = tool_downloader
    calls = []

    def request(*args, **kwargs):
        calls.append(True)
        raise HTTPError("https://example.test/runtime", 404, "Not found", {}, None)

    monkeypatch.setattr(helper.urllib.request, "urlopen", request)
    with pytest.raises(RuntimeError, match="HTTP 404"):
        helper.download("https://example.test/runtime", tmp_path / "runtime-x86_64")
    assert len(calls) == 1
    assert not list(tmp_path.iterdir())
