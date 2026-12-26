import json
import subprocess
import sys

import pytest

from rhythmokie.engine.pipeline import run


@pytest.mark.parametrize(
    "action, model",
    [
        ("no_vocals", None),
        ("analyze", None),
        ("practice", "htdemucs"),
        ("practice", "htdemucs_ft"),
        ("no_vocals", "spleeter-2stems"),
    ],
)
def test_legacy_actions_and_models_are_rejected(song, tmp_path, action, model):
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="Unsupported action or model"):
        run(song, output, tmp_path / "cache", action, model=model)
    assert not output.exists()


def test_worker_missing_input_returns_error(tmp_path):
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "rhythmokie.worker",
            "--source",
            str(tmp_path / "missing.mp3"),
            "--output",
            str(tmp_path),
            "--cache",
            str(tmp_path),
            "--action",
            "practice",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert process.returncode == 1
    assert json.loads(process.stdout)["event"] == "error"


def test_worker_can_run_as_its_own_process_group_leader(tmp_path):
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "rhythmokie.worker",
            "--source",
            str(tmp_path / "missing.mp3"),
            "--output",
            str(tmp_path),
            "--cache",
            str(tmp_path),
            "--action",
            "practice",
        ],
        start_new_session=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert process.returncode == 1
    assert json.loads(process.stdout)["event"] == "error"
    assert "Operation not permitted" not in process.stderr
