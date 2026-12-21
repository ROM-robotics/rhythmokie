import hashlib
import importlib.util
import io
import zipfile
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("windows_build", PROJECT / "scripts/build_windows.py")
windows = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(windows)


def test_verified_cached_download_does_not_contact_network(tmp_path, monkeypatch):
    target = tmp_path / "resource.zip"
    target.write_bytes(b"valid cached artifact")

    def network(*args, **kwargs):
        raise AssertionError("A verified resource must not be downloaded again")

    monkeypatch.setattr(windows.urllib.request, "urlopen", network)
    assert (
        windows.download_verified("https://example.test/file", target, windows.file_digest(target))
        == target
    )


def test_invalid_download_does_not_replace_cache(tmp_path, monkeypatch):
    target = tmp_path / "resource.zip"
    target.write_bytes(b"previous artifact")
    monkeypatch.setattr(windows.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"corrupt"))
    with pytest.raises(RuntimeError, match="SHA-256"):
        windows.download_verified("https://example.test/file", target, "0" * 64)
    assert target.read_bytes() == b"previous artifact"
    assert not target.with_name(target.name + ".part").exists()


@pytest.mark.parametrize("name", ["lyrics.json", "chords.json", "library.sqlite3", "model.ckpt"])
def test_user_data_and_model_weights_are_rejected(tmp_path, name):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / name).write_text("private local data")
    with pytest.raises(RuntimeError, match="User data or model checkpoint"):
        windows.publish_zip(bundle, tmp_path)
    assert not (tmp_path / "Rhythmokie-Windows-x86_64.zip").exists()


def test_zip_only_contains_staged_application_and_checksum(tmp_path):
    bundle = tmp_path / "bundle"
    (bundle / "_internal").mkdir(parents=True)
    (bundle / "Rhythmokie.exe").write_bytes(b"executable fixture")
    (bundle / "_internal/runtime.dll").write_bytes(b"runtime fixture")
    (tmp_path / "user_lyrics.json").write_text("user computer data outside bundle")
    archive = windows.publish_zip(bundle, tmp_path)
    with zipfile.ZipFile(archive) as zipped:
        assert set(zipped.namelist()) == {
            "Rhythmokie/Rhythmokie.exe",
            "Rhythmokie/_internal/runtime.dll",
        }
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert archive.with_suffix(".zip.sha256").read_text().startswith(expected)
