import http.client
import json
import socket
import urllib.request
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QLabel

from rhythmokie import stream
from rhythmokie.qr import encode as encode_qr
from rhythmokie.stream import (
    STREAM_PROTOCOL,
    STREAM_PROTOCOL_LABEL,
    StreamServer,
    build_playback_state,
    connect_url,
)
from rhythmokie.ui.about_tab import AboutTab
from rhythmokie.ui.stream_tab import StreamTab


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _sample_result():
    return {
        "title": "Sample Song",
        "song_id": "aaaaaaaaaaa",
        "separation_mode": "spleeter-2stems",
        "analysis": {
            "key": "C Major",
            "bpm": 120,
            "duration": 4,
            "chords": [
                {"start": 0, "end": 1.5, "label": "C", "confidence": 0.9},
                {"start": 1.5, "end": 3, "label": "Am", "confidence": 0.8},
            ],
        },
        "lyrics": {
            "status": "imported",
            "text": "First line\nSecond line",
            "lines": [
                {"text": "First line", "chords": [{"offset": 0, "label": "C"}]},
                {"text": "Second line", "chords": [{"offset": 0, "label": "Am"}]},
            ],
        },
    }


def test_qr_matrix_encodes_connection_url():
    payload = "http://192.168.1.50:8765/connect?protocol=http-sse"
    code = encode_qr(payload)
    matrix = code.matrix()
    assert len(matrix) == code.size == code.version * 4 + 17
    assert all(len(row) == code.size for row in matrix)
    for x, y in ((0, 0), (code.size - 7, 0), (0, code.size - 7)):
        assert matrix[y][x] and matrix[y + 1][x]
        assert matrix[y + 3][x + 3]
        assert not matrix[y + 1][x + 3]
    try:
        import cv2
        import numpy as np
    except ImportError:
        return
    image = np.where(np.array(matrix, dtype=np.uint8), 0, 255).astype(np.uint8)
    image = np.pad(image, 4, constant_values=255)
    image = cv2.resize(
        image,
        (image.shape[1] * 4, image.shape[0] * 4),
        interpolation=cv2.INTER_NEAREST,
    )
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(image)
    assert decoded == payload


def test_playback_state_contains_lyrics_chords_and_current_position():
    state = build_playback_state(
        _sample_result(),
        position_ms=1700,
        duration_ms=4000,
        playing=True,
        vocal_on=False,
        rhythm_on=True,
        track="Vocal Off · Rhythm On",
        model="spleeter-2stems",
        device="cpu",
    )
    assert state["title"] == "Sample Song"
    assert state["playing"] is True
    assert state["position_seconds"] == 1.7
    assert state["lyrics"]["status"] == "imported"
    assert [line["text"] for line in state["lyrics"]["lines"]] == [
        "First line",
        "Second line",
    ]
    assert [event["label"] for event in state["lyrics"]["events"]] == ["C", "Am"]
    assert [chord["label"] for chord in state["chords"]] == ["C", "Am"]
    assert state["current"]["line_index"] == 1
    assert state["current"]["line"] == "Second line"
    assert state["current"]["chord"] == "Am"
    assert state["mix"]["vocal_on"] is False
    assert state["mix"]["model"] == "spleeter-2stems"
    empty = build_playback_state(None)
    assert empty["playing"] is False
    assert empty["lyrics"]["lines"] == []
    assert empty["current"]["line_index"] is None


def test_stream_http_manifest_state_and_sse_updates():
    server = StreamServer(host="127.0.0.1", port=0, advertised_host="192.168.1.50")
    server.start()
    try:
        assert server.port > 0
        base = f"http://127.0.0.1:{server.port}"
        with urllib.request.urlopen(base + "/connect", timeout=3) as response:
            manifest = json.loads(response.read())
        assert manifest["protocol"] == STREAM_PROTOCOL
        assert manifest["protocol_label"] == STREAM_PROTOCOL_LABEL
        assert manifest["ip"] == "192.168.1.50"
        assert manifest["port"] == server.port
        assert manifest["qr_payload"] == connect_url("192.168.1.50", server.port)

        first = build_playback_state(
            _sample_result(), position_ms=500, duration_ms=4000, playing=True
        )
        server.update_state(first)
        with urllib.request.urlopen(base + "/state", timeout=3) as response:
            current = json.loads(response.read())
        assert current["sequence"] == 1
        assert current["current"]["line"] == "First line"
        assert current["title"] == "Sample Song"

        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        conn.request("GET", "/events")
        response = conn.getresponse()
        assert response.status == 200
        assert response.getheader("Content-Type").startswith("text/event-stream")

        def read_event():
            lines = []
            while True:
                line = response.readline().decode("utf-8")
                assert line, "SSE stream ended unexpectedly"
                if line == "\n":
                    break
                lines.append(line.rstrip("\n"))
            data = next(line[5:] for line in lines if line.startswith("data:"))
            assert "event: state" in lines
            return json.loads(data)

        initial = read_event()
        assert initial["sequence"] == 1
        second = build_playback_state(
            _sample_result(), position_ms=1800, duration_ms=4000, playing=True
        )
        second["title"] = "Updated Song"
        server.update_state(second)
        update = read_event()
        assert update["sequence"] == 2
        assert update["title"] == "Updated Song"
        assert update["current"]["line"] == "Second line"
        conn.close()
    finally:
        server.stop()
    assert not server.running


def test_stream_tab_default_on_shows_qr_and_can_be_turned_off(
    app, monkeypatch
):
    monkeypatch.setenv("RHYTHMOKIE_STREAM_IP", "192.168.1.50")
    monkeypatch.setenv("RHYTHMOKIE_STREAM_PORT", str(_free_port()))
    settings = QSettings()
    old_enabled = settings.value("stream/enabled")
    old_port = settings.value("stream/port")
    settings.remove("stream/enabled")
    settings.remove("stream/port")
    tab = StreamTab()
    try:
        assert tab.enabled.isChecked()
        assert tab.server is not None and tab.server.running
        assert tab.ip_value.text() == "192.168.1.50"
        assert tab.port_value.value() == tab.server.port
        assert tab.protocol_value.text() == STREAM_PROTOCOL_LABEL
        assert connect_url("192.168.1.50", tab.server.port) == tab.url_value.text()
        assert not tab.qr_label.pixmap().isNull()
        assert "ON" in tab.status.text()
        server_port = tab.server.port
        original = tab.server.snapshot()
        tab.set_playback_state(
            build_playback_state(
                _sample_result(), position_ms=500, duration_ms=4000, playing=True
            )
        )
        with urllib.request.urlopen(
            f"http://127.0.0.1:{server_port}/state", timeout=3
        ) as response:
            latest = json.loads(response.read())
        assert original["playing"] is False
        assert latest["playing"] is True
        assert latest["current"]["line"] == "First line"

        tab.enabled.setChecked(False)
        assert tab.server is None
        assert "OFF" in tab.status.text()
        assert not tab.qr_label.pixmap().isNull()
        tab.enabled.setChecked(True)
        assert tab.server is not None and tab.server.running
    finally:
        tab.shutdown()
        if old_enabled is None:
            settings.remove("stream/enabled")
        else:
            settings.setValue("stream/enabled", old_enabled)
        if old_port is None:
            settings.remove("stream/port")
        else:
            settings.setValue("stream/port", old_port)
        tab.deleteLater()
        app.processEvents()


def test_about_tab_names_company_models_and_streaming(app):
    tab = AboutTab()
    labels = [label.text() for label in tab.findChildren(QLabel)]
    text = "\n".join(labels)
    assert "R O M  D Y N A M I C S  Co.,Ltd" in text
    for keyword in (
        "Spleeter 2stems",
        "CPU",
        "XLANCE MSR",
        "CUDA",
        "WiFi",
        "QR",
        "Android",
        "Headphone",
        "Speaker",
        "hardware",
        "recording",
    ):
        assert keyword in text
    tab.deleteLater()
    app.processEvents()


def test_build_scripts_and_both_ubuntu_dockerfiles_include_stream_modules():
    project = Path(__file__).resolve().parents[1]
    build_app = (project / ".rom_docker/build_app.sh").read_text(encoding="utf-8")
    windows_build = (project / "scripts/build_windows.py").read_text(encoding="utf-8")
    for module in (
        "rhythmokie.stream",
        "rhythmokie.qr",
        "rhythmokie.ui.stream_tab",
        "rhythmokie.ui.about_tab",
    ):
        assert f"--hidden-import {module}" in build_app
        assert f'"{module}"' in windows_build
    for name in ("Dockerfile", "Dockerfile.ubuntu26"):
        dockerfile = (project / ".rom_docker" / name).read_text(encoding="utf-8")
        assert "COPY src/rhythmokie /opt/rhythmokie/src/rhythmokie" in dockerfile
        assert "WiFi stream/QR use Python stdlib" in dockerfile
    assert "FROM ubuntu:22.04" in (project / ".rom_docker/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "FROM ubuntu:26.04" in (project / ".rom_docker/Dockerfile.ubuntu26").read_text(
        encoding="utf-8"
    )


def test_local_ip_prefers_wifi_lan_and_skips_vpn_or_docker(monkeypatch):
    monkeypatch.delenv("RHYTHMOKIE_STREAM_IP", raising=False)
    monkeypatch.setattr(
        stream,
        "_interface_ipv4s",
        lambda: [
            ("outline-tun1", "10.0.85.5"),
            ("docker0", "172.17.0.1"),
            ("wlp0s20f3", "192.168.1.6"),
        ],
    )
    monkeypatch.setattr(stream, "_route_address", lambda: "10.0.85.5")
    assert stream.local_ip_candidates() == ["192.168.1.6"]
    assert stream.local_ip() == "192.168.1.6"
