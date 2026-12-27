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


def test_windows_artifact_and_executable_names_include_version(tmp_path):
    assert (
        windows.windows_artifact_name("v1.2.3")
        == "Rhythmokie-Windows-v1.2.3-x86_64.zip"
    )
    assert windows.executable_name("v1.2.3") == "Rhythmokie-v1.2.3.exe"
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "Rhythmokie.exe").write_bytes(b"executable fixture")
    renamed = windows.rename_bundle_executable(bundle, "v1.2.3")
    assert renamed == bundle / "Rhythmokie-v1.2.3.exe"
    assert renamed.read_bytes() == b"executable fixture"
    assert not (bundle / "Rhythmokie.exe").exists()


@pytest.mark.parametrize("name", ["lyrics.json", "chords.json", "library.sqlite3", "model.ckpt"])
def test_user_data_and_model_weights_are_rejected(tmp_path, name):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / name).write_text("private local data")
    with pytest.raises(RuntimeError, match="User data or model checkpoint"):
        windows.publish_zip(bundle, tmp_path, "v1.2.3")
    assert not (tmp_path / "Rhythmokie-Windows-v1.2.3-x86_64.zip").exists()


def test_zip_only_contains_staged_application_and_checksum(tmp_path):
    bundle = tmp_path / "bundle"
    (bundle / "_internal").mkdir(parents=True)
    (bundle / "Rhythmokie-v1.2.3.exe").write_bytes(b"executable fixture")
    (bundle / "_internal/runtime.dll").write_bytes(b"runtime fixture")
    (tmp_path / "user_lyrics.json").write_text("user computer data outside bundle")
    archive = windows.publish_zip(bundle, tmp_path, "v1.2.3")
    assert archive.name == "Rhythmokie-Windows-v1.2.3-x86_64.zip"
    with zipfile.ZipFile(archive) as zipped:
        assert set(zipped.namelist()) == {
            "Rhythmokie/Rhythmokie-v1.2.3.exe",
            "Rhythmokie/_internal/runtime.dll",
        }
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert archive.with_suffix(".zip.sha256").read_text().startswith(expected)


def test_bundled_model_weights_are_allowed_but_unrelated_models_are_rejected(tmp_path):
    bundle = tmp_path / "bundle"
    uvr = bundle / "_internal/rhythmokie/resources/models/uvr/MDX_Net_Models"
    spleeter = bundle / "_internal/rhythmokie/resources/models/spleeter"
    runtime_data = bundle / "_internal/onnxruntime/datasets"
    uvr.mkdir(parents=True)
    spleeter.mkdir(parents=True)
    runtime_data.mkdir(parents=True)
    (uvr / "xlance_vox_mss.ckpt").write_bytes(b"bundled UVR weight")
    (spleeter / "accompaniment.onnx").write_bytes(b"bundled Spleeter weight")
    (runtime_data / "sigmoid.onnx").write_bytes(b"package fixture")
    windows.ensure_no_user_data(bundle)
    stray = bundle / "_internal/rhythmokie/resources/extra.onnx"
    stray.write_bytes(b"unexpected model")
    with pytest.raises(RuntimeError, match="User data or model checkpoint"):
        windows.publish_zip(bundle, tmp_path, "v1.2.3")


def test_github_workflow_builds_windows_only_and_uploads_portable_artifact():
    workflows = sorted((PROJECT / ".github/workflows").glob("*.yml"))
    workflows += sorted((PROJECT / ".github/workflows").glob("*.yaml"))
    assert [path.name for path in workflows] == ["windows.yml"]
    workflow = workflows[0].read_text(encoding="utf-8")
    assert "runs-on: windows-latest" in workflow
    assert "ubuntu-" not in workflow
    assert "macos-" not in workflow
    assert "scripts/build_windows.py" in workflow
    assert "actions/upload-artifact@" in workflow
    assert "Rhythmokie-Windows-${{ steps.version.outputs.version }}-x86_64.zip" in workflow
    assert "artifacts.py version --source ." in workflow
    assert "workflow_dispatch" in workflow
    assert "tags:" in workflow
    assert '"**"' in workflow


def test_prepare_spleeter_models_runs_verified_asset_helper(tmp_path, monkeypatch):
    calls = []

    def run(arguments, check):
        calls.append((arguments, check))
        destination = Path(arguments[arguments.index("--destination") + 1])
        destination.mkdir(parents=True)
        (destination / "accompaniment.onnx").write_bytes(b"model fixture")

    monkeypatch.setattr(windows.subprocess, "run", run)
    models = windows.prepare_spleeter_models(tmp_path)
    assert models == tmp_path / "resources" / "models" / "spleeter"
    arguments, check = calls[0]
    assert arguments[1].endswith(".rom_docker/prepare_spleeter_assets.py")
    assert arguments[arguments.index("--source") + 1] == str(windows.PROJECT)
    assert arguments[arguments.index("--destination") + 1] == str(models)
    assert check is True
