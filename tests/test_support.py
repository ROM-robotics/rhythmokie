import hashlib
import json
import os
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from rhythmokie import support


@pytest.fixture(autouse=True)
def isolated_support_config(tmp_path, monkeypatch):
    config = tmp_path / "gpu_support.json"
    config.write_text(json.dumps({"schema": 1, "version": "test", "packs": {}}))
    monkeypatch.setattr(support, "CONFIG_PATH", config)


def _make_pack_zip(path: Path, platform: str = "ubuntu26") -> str:
    files = []
    contents = {
        "README.txt": (b"GPU pack readme\n", None),
        "models/uvr/MDX_Net_Models/model.ckpt": (b"model bytes", "models"),
        "site-packages/torch/__init__.py": (b"# torch\n", "driver"),
        "site-packages/torchaudio/__init__.py": (b"# torchaudio\n", "driver"),
        "site-packages/nvidia/cublas/lib/libcublas.so.12": (b"cuda lib", "driver"),
    }
    for index in range(7):
        contents[f"models/uvr/MDX_Net_Models/model{index}.ckpt"] = (
            b"model bytes",
            "models",
        )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, (data, group) in contents.items():
            archive.writestr(name, data)
            files.append(
                {
                    "path": name,
                    "size": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "group": group,
                }
            )
        manifest = {
            "schema": 1,
            "version": "test-1",
            "platform": platform,
            "label": "Ubuntu 26.04",
            "instruction_only": False,
            "groups": {"models": {"bytes": 80}, "driver": {"bytes": 25}},
            "files": files,
        }
        archive.writestr("manifest.json", json.dumps(manifest))
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def local_server(tmp_path):
    directory = tmp_path / "served"
    directory.mkdir()
    pack = directory / "pack.zip"
    sha = _make_pack_zip(pack)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            data = pack.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/pack.zip"
    yield url, sha, pack.stat().st_size
    server.shutdown()
    server.server_close()


def test_platform_key_reads_ubuntu_versions(tmp_path):
    release = tmp_path / "os-release"
    release.write_text('ID=ubuntu\nVERSION_ID="22.04"\n', encoding="utf-8")
    assert support.platform_key(release) == "ubuntu22"
    release.write_text('ID=ubuntu\nVERSION_ID="26.04"\n', encoding="utf-8")
    assert support.platform_key(release) == "ubuntu26"


def test_google_drive_links_become_direct_download_urls():
    assert support.direct_download_url(
        "https://drive.google.com/file/d/abc123/view?usp=sharing"
    ) == "https://drive.google.com/uc?export=download&id=abc123&confirm=t"
    direct = "https://example.test/file.zip"
    assert support.direct_download_url(direct) == direct


def test_download_verifies_checksum_extracts_groups_and_saves_install_state(
    tmp_path, monkeypatch, local_server
):
    url, sha, size = local_server
    monkeypatch.setenv("RHYTHMOKIE_GPU_PACK_ROOT", str(tmp_path / "packs"))
    progress = []
    result = support.download_and_install(
        url,
        sha,
        expected_size=size,
        key="ubuntu26",
        progress=lambda stage, percent: progress.append((stage, percent)),
    )
    assert result["installed"]
    root = support.pack_root("ubuntu26")
    assert (root / "models/uvr/MDX_Net_Models/model.ckpt").read_bytes() == b"model bytes"
    assert (root / "site-packages/torch/__init__.py").is_file()
    state = json.loads((root / "installed.json").read_text(encoding="utf-8"))
    assert "site-packages/nvidia/cublas/lib" in state["library_dirs"]
    assert ("download", 100.0) in [(stage, round(value, 1)) for stage, value in progress]
    assert any(stage == "models" and value == 100.0 for stage, value in progress)
    assert any(stage == "driver" and value == 100.0 for stage, value in progress)
    assert support.installed_info("ubuntu26")["installed"]


def test_wrong_checksum_is_rejected_without_installing(tmp_path, monkeypatch, local_server):
    url, _sha, size = local_server
    monkeypatch.setenv("RHYTHMOKIE_GPU_PACK_ROOT", str(tmp_path / "packs"))
    with pytest.raises(RuntimeError, match="checksum"):
        support.download_and_install(
            url, "0" * 64, expected_size=size, key="ubuntu26", progress=lambda *_: None
        )
    assert not support.pack_root("ubuntu26").exists()


def test_worker_environment_uses_installed_pack_paths(tmp_path, monkeypatch, local_server):
    url, sha, size = local_server
    monkeypatch.setenv("RHYTHMOKIE_GPU_PACK_ROOT", str(tmp_path / "packs"))
    support.download_and_install(url, sha, expected_size=size, key="ubuntu26")
    monkeypatch.setattr(support, "platform_key", lambda *args, **kwargs: "ubuntu26")
    env = support.worker_env_overrides()
    root = support.pack_root("ubuntu26")
    assert env["RHYTHMOKIE_GPU_SITE_PACKAGES"] == str(root / "site-packages")
    assert env["RHYTHMOKIE_UVR_MODELS"] == str(root / "models/uvr")
    assert str(root / "site-packages") in env["PYTHONPATH"]
    search_variable = "PATH" if os.name == "nt" else "LD_LIBRARY_PATH"
    assert str(root / "site-packages/nvidia/cublas/lib") in env[search_variable]


def test_unsafe_manifest_path_is_rejected(tmp_path, monkeypatch):
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "schema": 1,
                    "platform": "ubuntu26",
                    "files": [
                        {"path": "../escape.txt", "size": 1, "sha256": "0" * 64, "group": None}
                    ],
                }
            ),
        )
    monkeypatch.setenv("RHYTHMOKIE_GPU_PACK_ROOT", str(tmp_path / "packs"))
    sha = hashlib.sha256(bad.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="unsafe path|invalid path"):
        support.download_and_install(
            bad.as_uri(), sha, expected_size=bad.stat().st_size, key="ubuntu26"
        )


def test_windows_pack_contains_instructions_only(tmp_path):
    import importlib.util

    project = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "gpu_pack_builder", project / ".rom_docker/build_gpu_support_packs.py"
    )
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    target, info = builder.build_windows_pack(tmp_path)
    assert info["instruction_only"] is True
    with zipfile.ZipFile(target) as archive:
        names = set(archive.namelist())
        assert names == {"README.txt", "manifest.json"}
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["instruction_only"] is True
        assert manifest["platform"] == "windows11"
        assert "nvidia-smi" in archive.read("README.txt").decode("utf-8")


def test_google_drive_confirmation_form_and_cookie_are_followed(
    tmp_path, monkeypatch
):
    pack = tmp_path / "pack.zip"
    sha = _make_pack_zip(pack, platform="ubuntu26")
    requests_seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests_seen.append((self.path, self.headers.get("Cookie", "")))
            if self.path.startswith("/view"):
                body = (
                    "<html><body><form action='/confirm' method='get'>"
                    "<input type='hidden' name='id' value='abc'>"
                    "<input type='hidden' name='confirm' value='t'>"
                    "</form></body></html>"
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Set-Cookie", "confirm=ok; Path=/")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path.startswith("/confirm") and "confirm=ok" in self.headers.get("Cookie", ""):
                data = pack.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_response(403)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("RHYTHMOKIE_GPU_PACK_ROOT", str(tmp_path / "packs"))
        url = f"http://127.0.0.1:{server.server_address[1]}/view"
        result = support.download_and_install(
            url, sha, expected_size=pack.stat().st_size, key="ubuntu26"
        )
        assert result["installed"]
        assert any(path.startswith("/confirm?id=abc&confirm=t") for path, _ in requests_seen)
        assert any("confirm=ok" in cookie for _, cookie in requests_seen)
    finally:
        server.shutdown()
        server.server_close()
