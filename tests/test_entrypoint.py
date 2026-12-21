import sys

from rhythmokie.__main__ import main
from rhythmokie.ui.jobs import worker_command


def test_frozen_worker_uses_application_dispatch(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    program, arguments = worker_command(["--library", "/tmp/library", "--song", "aaaaaaaaaaa"])
    assert program == sys.executable
    assert arguments == ["--worker", "--library", "/tmp/library", "--song", "aaaaaaaaaaa"]


def test_source_worker_uses_python_module(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert worker_command(["--help"])[1] == ["-u", "-m", "rhythmokie.worker", "--help"]


def test_worker_dispatch_does_not_open_a_window(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["rhythmokie", "--worker", "--help"])
    monkeypatch.setattr("rhythmokie.worker.main", lambda: 7)
    assert main() == 7
    assert sys.argv == ["rhythmokie", "--help"]


def test_version_does_not_open_a_window(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["rhythmokie", "--version"])
    assert main() == 0
    assert "Rhythmokie 0.1.0" in capsys.readouterr().out
