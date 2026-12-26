"""WiFi stream settings tab with endpoint details and scannable QR code."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.qr import encode as encode_qr
from rhythmokie.stream import (
    DEFAULT_STREAM_PORT,
    STREAM_PROTOCOL_LABEL,
    StreamServer,
    build_playback_state,
    connect_url,
    local_ip,
)


def _setting_bool(settings, key: str, default: bool) -> bool:
    value = settings.value(key, default)
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def qr_pixmap(payload: str, *, target: int = 204) -> QPixmap:
    """Render a high-contrast QR code with the standard four-module quiet zone."""
    code = encode_qr(payload)
    matrix = code.matrix()
    quiet = 4
    modules = len(matrix) + quiet * 2
    scale = max(2, min(8, target // modules))
    size = modules * scale
    image = QImage(size, size, QImage.Format.Format_RGB32)
    image.fill(QColor("#FFFFFF"))
    painter = QPainter(image)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#000000"))
    for row, values in enumerate(matrix):
        for column, dark in enumerate(values):
            if dark:
                painter.drawRect(
                    (column + quiet) * scale,
                    (row + quiet) * scale,
                    scale,
                    scale,
                )
    painter.end()
    return QPixmap.fromImage(image)


class StreamTab(QWidget):
    """Configure the default-on local WiFi stream and show its connection QR."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtCore import QSettings

        self.settings = QSettings()
        self.server: StreamServer | None = None
        self._last_state = build_playback_state(None)
        self._last_error = ""
        self._last_payload = ""
        default_port = DEFAULT_STREAM_PORT
        override = os.environ.get("RHYTHMOKIE_STREAM_PORT", "").strip()
        if override:
            try:
                candidate = int(override)
                if 1 <= candidate <= 65535:
                    default_port = candidate
            except ValueError:
                pass
        try:
            saved_port = int(self.settings.value("stream/port", default_port))
        except (TypeError, ValueError):
            saved_port = default_port
        if not 1 <= saved_port <= 65535:
            saved_port = default_port
        self._build(saved_port)
        self.enabled.setChecked(_setting_bool(self.settings, "stream/enabled", True))
        self._sync_view()
        if self.enabled.isChecked():
            self._start_server()
            self._sync_view()

    def _build(self, port: int) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 6)
        layout.setSpacing(6)
        title = QLabel("WiFi Stream · Android ဖုန်းတွေဆီ ပို့ရန်")
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        layout.addWidget(title)
        description = QLabel(
            "Lyrics၊ chords နဲ့ playback state ကို တူညီတဲ့ WiFi ပေါ်က Android client တွေဆီ "
            "stream ပို့ပါတယ်။ Default အားဖြင့် ON ဖြစ်ပြီး ဒီ tab က checkbox နဲ့ OFF လုပ်နိုင်ပါတယ်။"
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 12px;")
        layout.addWidget(description)
        body = QHBoxLayout()
        body.setSpacing(12)
        controls = QVBoxLayout()
        controls.setSpacing(6)
        self.enabled = QCheckBox("Stream playback state over WiFi (default ON)")
        self.enabled.setObjectName("streamEnabled")
        self.enabled.toggled.connect(self._toggle)
        controls.addWidget(self.enabled)
        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
        form.setContentsMargins(10, 8, 10, 8)
        form.setSpacing(4)
        self.ip_value = QLabel()
        self.ip_value.setObjectName("streamIpValue")
        self.ip_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("IP address", self.ip_value)
        self.port_value = QSpinBox()
        self.port_value.setObjectName("streamPortValue")
        self.port_value.setRange(1, 65535)
        self.port_value.setValue(port)
        self.port_value.setKeyboardTracking(False)
        self.port_value.setAccessibleName("WiFi stream port")
        self.port_value.valueChanged.connect(self._port_changed)
        form.addRow("Port", self.port_value)
        self.protocol_value = QLabel(STREAM_PROTOCOL_LABEL)
        self.protocol_value.setObjectName("streamProtocolValue")
        self.protocol_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Protocol", self.protocol_value)
        self.url_value = QLineEdit()
        self.url_value.setObjectName("streamUrlValue")
        self.url_value.setReadOnly(True)
        self.url_value.setAccessibleName("WiFi stream connection URL")
        form.addRow("Connect URL", self.url_value)
        controls.addWidget(card)
        self.status = QLabel()
        self.status.setObjectName("streamStatus")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        controls.addWidget(self.status)
        hint = QLabel(
            "Android client က QR ကို scan ဖတ်ပြီး /events (Server-Sent Events JSON) "
            "သို့မဟုတ် /state ကနေ လက်ရှိ chord, lyrics line နဲ့ playback time ကို ရယူနိုင်ပါတယ်။"
        )
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size: 12px;")
        controls.addWidget(hint)
        controls.addStretch(1)
        body.addLayout(controls, 1)

        qr_column = QVBoxLayout()
        qr_column.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.qr_label = QLabel()
        self.qr_label.setObjectName("streamQrLabel")
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setAccessibleName("WiFi stream QR code")
        self.qr_label.setToolTip("Scan to connect a future Rhythmokie Android client")
        self.qr_label.setStyleSheet(
            "background: #FFFFFF; border: 1px solid #C6C6C6; border-radius: 10px; padding: 8px;"
        )
        qr_column.addWidget(self.qr_label)
        qr_caption = QLabel("Scan for IP, port & protocol")
        qr_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_caption.setObjectName("muted")
        qr_column.addWidget(qr_caption)
        body.addLayout(qr_column)
        layout.addLayout(body)

    def set_playback_state(self, state: dict) -> None:
        """Publish a snapshot; retained while off and pushed again when re-enabled."""
        self._last_state = state
        if self.server is not None and self.server.running:
            self.server.update_state(state)

    def _start_server(self) -> bool:
        self._stop_server()
        ip = local_ip()
        port = int(self.port_value.value())
        server = StreamServer(port=port, advertised_host=ip)
        try:
            server.start()
        except OSError as error:
            self._last_error = f"Stream unavailable on {ip}:{port} — {error}"
            return False
        self.server = server
        self._last_error = ""
        server.update_state(self._last_state)
        return True

    def _stop_server(self) -> None:
        if self.server is not None:
            self.server.stop()
            self.server = None

    def _toggle(self, enabled: bool) -> None:
        if enabled:
            if not self._start_server():
                self.enabled.blockSignals(True)
                self.enabled.setChecked(False)
                self.enabled.blockSignals(False)
                self.settings.setValue("stream/enabled", False)
            else:
                self.settings.setValue("stream/enabled", True)
        else:
            self._stop_server()
            self.settings.setValue("stream/enabled", False)
        self._sync_view()

    def _port_changed(self, value: int) -> None:
        self.settings.setValue("stream/port", int(value))
        if not self.enabled.isChecked():
            self._sync_view()
            return
        previous = self.server.port if self.server is not None else None
        if self._start_server():
            self._sync_view()
            return
        failed_message = self._last_error
        if previous is not None and previous != value:
            self.port_value.blockSignals(True)
            self.port_value.setValue(previous)
            self.port_value.blockSignals(False)
            self.settings.setValue("stream/port", previous)
            if self._start_server():
                self._last_error = f"{failed_message}; still streaming on port {previous}."
        self._sync_view()

    def _sync_view(self) -> None:
        if self.server is not None and self.server.running:
            ip = self.server.advertised_host
            port = self.server.port
            enabled = True
        else:
            ip = local_ip()
            port = int(self.port_value.value())
            enabled = False
        payload = connect_url(ip, port)
        self.ip_value.setText(ip)
        self.url_value.setText(payload)
        self.url_value.setCursorPosition(0)
        if enabled:
            message = f"ON · Streaming on {ip}:{port} · {STREAM_PROTOCOL_LABEL}"
            if self._last_error:
                message += f" · {self._last_error}"
            self.status.setText(message)
            self.status.setToolTip(payload)
        elif self.enabled.isChecked() and self._last_error:
            self.status.setText(self._last_error)
        else:
            self.status.setText("OFF · WiFi streaming is disabled.")
        if payload != self._last_payload or self.qr_label.pixmap().isNull():
            self.qr_label.setPixmap(qr_pixmap(payload))
            self._last_payload = payload
        self.qr_label.setToolTip(f"Scan: {payload}")

    def shutdown(self) -> None:
        self._stop_server()
        if hasattr(self, "enabled") and self.enabled.isChecked():
            # Preserve the user's enabled preference for the next app start.
            self.settings.setValue("stream/enabled", True)
