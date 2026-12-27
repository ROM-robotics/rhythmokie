import importlib.util
import io
import json
import os
import shutil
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


def test_target_os_reads_os_release_for_appimage_name(tmp_path, monkeypatch):
    release = tmp_path / "os-release"
    release.write_text('ID=ubuntu\nVERSION_ID="22.04"\n', encoding="utf-8")
    monkeypatch.setenv("RHYTHMOKIE_OS_RELEASE", str(release))
    monkeypatch.delenv("RHYTHMOKIE_TARGET_OS", raising=False)
    info = artifacts.target_os()
    assert info["target_os"] == "Ubuntu 22.04"
    assert info["os_name"] == "Ubuntu"
    assert info["os_version"] == "22.04"
    assert info["os_slug"] == "Ubuntu-22.04"


def test_target_os_name_can_be_overridden_for_build(monkeypatch):
    monkeypatch.setenv("RHYTHMOKIE_TARGET_OS", "Ubuntu 26.04")
    info = artifacts.target_os()
    assert info["target_os"] == "Ubuntu 26.04"
    assert info["os_slug"] == "Ubuntu-26.04"


def test_project_version_uses_current_or_nearest_git_tag(tmp_path):
    git = shutil.which("git")
    if not git:
        pytest.skip("git is required for tag version resolution")
    source = tmp_path / "repo"
    source.mkdir()
    (source / "pyproject.toml").write_text(
        '[project]\nname = "rhythmokie"\nversion = "9.9.9"\n', encoding="utf-8"
    )

    def run(*args):
        subprocess.run(
            [git, "-C", str(source), *args],
            check=True,
            capture_output=True,
            text=True,
        )

    run("init", "-q")
    run("config", "user.name", "Test User")
    run("config", "user.email", "test@example.com")
    run("add", "pyproject.toml")
    run("commit", "-qm", "initial")
    assert artifacts.project_version(source) == "9.9.9"
    run("tag", "v1.2.3")
    assert artifacts.project_version(source) == "v1.2.3"

    (source / "app.txt").write_text("change\n", encoding="utf-8")
    run("add", "app.txt")
    run("commit", "-qm", "after tag")
    assert artifacts.project_version(source) == "v1.2.3"

    run("tag", "release/v1.3.0")
    assert artifacts.project_version(source) == "release-v1.3.0"


def test_appimage_and_build_info_include_target_os_and_tag_version():
    build_app = (PROJECT / ".rom_docker/build_app.sh").read_text(encoding="utf-8")
    assert 'target-os --slug' in build_app
    assert 'artifacts.py" version --source "$source_root"' in build_app
    assert 'Rhythmokie-${target_os_slug}-${app_version}-x86_64.AppImage' in build_app
    assert '> "$portable_root/build-info.json"' in build_app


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


def test_torch_download_resumes_after_timeout_without_total_time_cap(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "install_torch", PROJECT / ".rom_docker/install_torch.py"
    )
    torch_install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(torch_install)
    monkeypatch.setattr(torch_install, "_addresses", lambda host: ["203.0.113.10"])
    commands = []
    target = tmp_path / "torch.whl"

    def run(command, **kwargs):
        commands.append(command)
        partial = Path(command[command.index("--output") + 1])
        if len(commands) == 1:
            partial.write_bytes(b"partial wheel bytes")
            return subprocess.CompletedProcess(command, 28, "", "Operation timed out")
        partial.write_bytes(b"partial wheel bytes complete")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(torch_install.subprocess, "run", run)
    torch_install._curl("https://download-r2.pytorch.org/whl/torch.whl", target)
    assert len(commands) == 2
    assert "--continue-at" in commands[0] and "-" in commands[0]
    assert "--max-time" not in commands[0]
    assert commands[0][commands[0].index("--output") + 1] == str(tmp_path / "torch.whl.part")
    assert target.read_bytes() == b"partial wheel bytes complete"
    assert not (tmp_path / "torch.whl.part").exists()


def test_both_dockerfiles_reuse_target_os_torch_wheel_cache():
    for name, folder in (("Dockerfile", "ubuntu22"), ("Dockerfile.ubuntu26", "ubuntu26")):
        dockerfile = (PROJECT / ".rom_docker" / name).read_text(encoding="utf-8")
        assert f"source=.rom_docker/torch-wheels/{folder}" in dockerfile
        assert "target=/torch-wheels-cache" in dockerfile
        assert "torch-wheels-cache" in dockerfile
    ignore = (PROJECT / ".gitignore").read_text(encoding="utf-8")
    assert ".rom_docker/torch-wheels/ubuntu22/*" in ignore
    assert ".rom_docker/torch-wheels/ubuntu26/*" in ignore


def test_torch_prepare_only_downloads_without_pip_install(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "install_torch_prepare", PROJECT / ".rom_docker/install_torch.py"
    )
    torch_install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(torch_install)
    wheel = tmp_path / "torch.whl"
    wheel.write_bytes(b"verified wheel")
    calls = []
    monkeypatch.setattr(torch_install, "prepare_wheels", lambda cache: [wheel])
    monkeypatch.setattr(torch_install.subprocess, "run", lambda *a, **kw: calls.append(a))
    assert torch_install.prepare_wheels(tmp_path) == [wheel]
    assert calls == []


def test_torch_install_uses_offline_wheelhouse(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "install_torch_offline", PROJECT / ".rom_docker/install_torch.py"
    )
    torch_install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(torch_install)
    wheel = tmp_path / "torch.whl"
    commands = []
    monkeypatch.setattr(torch_install, "prepare_wheels", lambda cache: [wheel])
    monkeypatch.setattr(torch_install.subprocess, "run", lambda cmd, **kw: commands.append(cmd))
    torch_install.install(tmp_path)
    assert commands and "--no-index" in commands[0]
    assert "--find-links" in commands[0]
    assert str(tmp_path) in commands[0]
    assert "--index-url" not in commands[0]


def test_torch_prepare_downloads_all_dependencies_into_cache(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "install_torch_download", PROJECT / ".rom_docker/install_torch.py"
    )
    torch_install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(torch_install)
    wheel = tmp_path / "torch.whl"
    commands = []
    monkeypatch.setattr(torch_install.subprocess, "run", lambda cmd, **kw: commands.append(cmd))
    torch_install.prepare_dependencies(tmp_path, [wheel])
    assert commands and "download" in commands[0]
    assert "--only-binary=:all:" in commands[0]
    assert "--dest" in commands[0] and str(tmp_path) in commands[0]
    assert str(wheel) in commands[0]


def test_pyinstaller_bundle_prunes_headers_tests_and_triton_but_keeps_runtime(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "prune_bundle", PROJECT / ".rom_docker/prune_bundle.py"
    )
    prune = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prune)
    internal = tmp_path / "_internal"
    files = [
        "triton/_C/libtriton.so",
        "torch/include/torch/csrc/api.h",
        "torch/testing/__init__.py",
        "torch/testing/_internal/logging_tensor.py",
        "torch/fx/passes/tests/test_fx.py",
        "nvidia/nccl/include/nccl.h",
        "nvidia/nccl/lib/libnccl.so.2",
        "scipy/stats/tests/test_stats.py",
        "numba/tests/test_numba.py",
        "torch/lib/libtorch_cuda.so",
    ]
    for name in files:
        target = internal / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x" * 64)
    freed = prune.prune_bundle(internal)
    assert freed > 0
    for name in (
        "triton/_C/libtriton.so",
        "torch/include/torch/csrc/api.h",
        "torch/fx/passes/tests/test_fx.py",
        "nvidia/nccl/include/nccl.h",
        "scipy/stats/tests/test_stats.py",
        "numba/tests/test_numba.py",
    ):
        assert not (internal / name).exists(), name
    for name in (
        "torch/testing/__init__.py",
        "torch/testing/_internal/logging_tensor.py",
        "nvidia/nccl/lib/libnccl.so.2",
        "torch/lib/libtorch_cuda.so",
    ):
        assert (internal / name).exists(), name


def test_build_app_prunes_bundle_before_creating_appimage():
    build_app = (PROJECT / ".rom_docker/build_app.sh").read_text(encoding="utf-8")
    assert 'prune_bundle.py" "$portable_root/_internal"' in build_app
    assert build_app.index("prune_bundle.py") < build_app.index("appimage_name=")


def test_preview_bundle_prunes_cusolver_and_unused_qt_modules(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "prune_bundle_qt", PROJECT / ".rom_docker/prune_bundle.py"
    )
    prune = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prune)
    internal = tmp_path / "_internal"
    removed_files = [
        "nvidia/cusolver/lib/libcusolver.so.11",
        "nvidia/cusolver/include/cusolverDn.h",
        "PySide6/Qt/lib/libQt6WebEngineCore.so.6",
        "PySide6/Qt/lib/libQt6Designer.so.6",
        "PySide6/Qt/qml/QtQuick/Controls.2/qmldir",
        "PySide6/Qt/translations/qtbase_en.qm",
        "PySide6/Qt/resources/qtwebengine_resources.pak",
        "PySide6/Qt/plugins/sqldrivers/libqsqlite.so",
        "PySide6/Qt/plugins/assetimporters/libassimp.so",
        "PySide6/Qt/libexec/QtWebEngineProcess",
        "PySide6/QtWebEngineCore.abi3.so",
        "PySide6/assistant",
    ]
    kept_files = [
        "nvidia/cudnn/lib/libcudnn.so.9",
        "PySide6/Qt/lib/libQt6Core.so.6",
        "PySide6/Qt/lib/libQt6Gui.so.6",
        "PySide6/Qt/lib/libQt6Widgets.so.6",
        "PySide6/Qt/lib/libQt6Multimedia.so.6",
        "PySide6/Qt/lib/libQt6Quick.so.6",
        "PySide6/Qt/lib/libQt6Qml.so.6",
        "PySide6/Qt/lib/libQt6QmlMeta.so.6",
        "PySide6/Qt/lib/libQt6QmlModels.so.6",
        "PySide6/Qt/lib/libQt6QmlWorkerScript.so.6",
        "PySide6/Qt/lib/libQt6Network.so.6",
        "PySide6/Qt/plugins/platforms/libqxcb.so",
        "PySide6/Qt/plugins/multimedia/libffmpegmediaplugin.so",
        "PySide6/QtCore.abi3.so",
        "PySide6/QtWidgets.abi3.so",
        "PySide6/QtMultimedia.abi3.so",
    ]
    for name in removed_files + kept_files:
        target = internal / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x" * 64)
    freed = prune.prune_bundle(internal)
    assert freed > 0
    for name in removed_files:
        assert not (internal / name).exists(), name
    for name in kept_files:
        assert (internal / name).exists(), name


def test_slim_appimage_build_excludes_gpu_support_pack_contents():
    build_app = (PROJECT / ".rom_docker/build_app.sh").read_text(encoding="utf-8")
    for flag in (
        "--exclude-module torch",
        "--exclude-module torchaudio",
        "--exclude-module nvidia",
        "--exclude-module triton",
    ):
        assert flag in build_app
    assert "--collect-all torch" not in build_app
    assert "--collect-all nvidia" not in build_app
    assert "models/uvr:rhythmokie/resources/models/uvr" not in build_app
    config = json.loads(
        (PROJECT / "src/rhythmokie/resources/gpu_support.json").read_text(encoding="utf-8")
    )
    assert set(config["packs"]) == {"ubuntu22", "ubuntu26", "windows11"}
    assert config["packs"]["windows11"]["instruction_only"] is True
