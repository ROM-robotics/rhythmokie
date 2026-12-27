"""Share tab: export playlist packs and send/receive them over WiFi (RKSHARE/1)."""

from __future__ import annotations

import os
import shutil
import socket
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rhythmokie.share import (
    DEFAULT_DISCOVERY_PORT,
    DEFAULT_SHARE_PORT,
    SHARE_PROTOCOL_LABEL,
    ShareError,
    ShareService,
    discover_peers,
    export_playlist_pack,
    send_pack,
)
from rhythmokie.stream import local_ip


def _setting_bool(settings, key: str, default: bool) -> bool:
    value = settings.value(key, default)
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _port_setting(settings, key: str, env_name: str, default: int) -> int:
    candidate = default
    override = os.environ.get(env_name, "").strip()
    if override:
        try:
            value = int(override)
            if 0 <= value <= 65535:
                candidate = value
        except ValueError:
            pass
    else:
        try:
            value = int(settings.value(key, default))
            if 1 <= value <= 65535:
                candidate = value
        except (TypeError, ValueError):
            pass
    return candidate


class ShareTab(QWidget):
    """WiFi playlist sharing: export packs, discover peers and receive packs."""

    scan_finished = Signal(list)
    send_finished = Signal(bool, str)
    send_progress = Signal(int, int)
    send_status = Signal(str)
    export_finished = Signal(bool, str)
    receive_finished = Signal(bool, str)
    event_message = Signal(str)

    def __init__(
        self,
        library_provider=None,
        library_changed=None,
        parent=None,
    ):
        super().__init__(parent)
        self.library_provider = library_provider
        self.library_changed = library_changed
        self.settings = QSettings()
        self.service: ShareService | None = None
        self.peers: list[dict] = []
        self._scanning = False
        self._sending = False
        self._exporting = False
        self._send_cancel = threading.Event()
        self._send_label = ""
        self._last_error = ""
        self.device_name = str(
            self.settings.value("share/device_name")
            or f"{socket.gethostname()} (Desktop)"
        )
        self._requested_port = _port_setting(
            self.settings, "share/port", "RHYTHMOKIE_SHARE_PORT", DEFAULT_SHARE_PORT
        )
        self._requested_discovery_port = _port_setting(
            self.settings,
            "share/discovery_port",
            "RHYTHMOKIE_SHARE_DISCOVERY_PORT",
            DEFAULT_DISCOVERY_PORT,
        )
        self._build()
        self.scan_finished.connect(self._on_scan_finished)
        self.send_finished.connect(self._on_send_finished)
        self.send_progress.connect(self._on_send_progress)
        self.send_status.connect(self._set_activity)
        self.export_finished.connect(self._on_export_finished)
        self.receive_finished.connect(self._on_receive_finished)
        self.event_message.connect(self._set_activity)
        self.refresh_songs()
        self.enabled.setChecked(_setting_bool(self.settings, "share/enabled", True))
        self._sync_view()
        if self.enabled.isChecked():
            if not self._start_service():
                self.enabled.blockSignals(True)
                self.enabled.setChecked(False)
                self.enabled.blockSignals(False)
                self.settings.setValue("share/enabled", False)
            self._sync_view()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 6)
        layout.setSpacing(6)
        title = QLabel("Share · WiFi ကနေ playlist ပို့/လက်ခံရန်")
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        layout.addWidget(title)
        description = QLabel(
            "Desktop မှာ model နဲ့ ခွဲထားတဲ့ audio၊ lyrics၊ chords တွေကို .rkpack playlist "
            "အဖြစ် export လုပ်ပြီး တူညီတဲ့ WiFi ပေါ်က Rhythmokie device တွေဆီ "
            "RKSHARE/1 protocol နဲ့ တိုက်ရိုက်ပို့နိုင်ပါတယ်။"
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 12px;")
        layout.addWidget(description)

        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        self.enabled = QCheckBox("Receive playlists on WiFi")
        self.enabled.setObjectName("shareEnabled")
        self.enabled.toggled.connect(self._toggle)
        status_row.addWidget(self.enabled)
        self.status = QLabel()
        self.status.setObjectName("shareStatus")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        status_row.addWidget(self.status, 1)
        layout.addLayout(status_row)

        body = QHBoxLayout()
        body.setSpacing(10)

        receive_card = QFrame()
        receive_card.setObjectName("card")
        receive_layout = QVBoxLayout(receive_card)
        receive_layout.setContentsMargins(10, 8, 10, 8)
        receive_layout.setSpacing(4)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(3)
        self.device_value = QLabel(self.device_name)
        self.device_value.setObjectName("shareDeviceValue")
        self.device_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Device", self.device_value)
        self.ip_value = QLabel(local_ip())
        self.ip_value.setObjectName("shareIpValue")
        self.ip_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("IP address", self.ip_value)
        self.port_value = QLabel(str(self._requested_port))
        self.port_value.setObjectName("sharePortValue")
        self.port_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("TCP port", self.port_value)
        self.discovery_port_value = QLabel(str(self._requested_discovery_port))
        self.discovery_port_value.setObjectName("shareDiscoveryPortValue")
        self.discovery_port_value.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        form.addRow("UDP discovery", self.discovery_port_value)
        self.protocol_value = QLabel(f"{SHARE_PROTOCOL_LABEL} · UDP discovery + TCP transfer")
        self.protocol_value.setObjectName("shareProtocolValue")
        self.protocol_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Protocol", self.protocol_value)
        receive_layout.addLayout(form)
        import_row = QHBoxLayout()
        self.import_button = QPushButton("Import .rkpack / ZIP from disk…")
        self.import_button.clicked.connect(self._import_zip)
        import_row.addWidget(self.import_button)
        receive_layout.addLayout(import_row)
        hint = QLabel(
            "လက်ခံလိုက်တဲ့ pack ကို library ထဲ ပြန်ထည့်ပြီး stems၊ lyrics၊ "
            "chords အတိုင်း အသံဖွင့်နိုင်ပါတယ်။"
        )
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size: 12px;")
        receive_layout.addWidget(hint)
        receive_layout.addStretch(1)
        body.addWidget(receive_card, 2)

        export_card = QFrame()
        export_card.setObjectName("card")
        export_layout = QVBoxLayout(export_card)
        export_layout.setContentsMargins(10, 8, 10, 8)
        export_layout.setSpacing(4)
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Playlist name"))
        self.playlist_name = QLineEdit(f"Rhythmokie Playlist {datetime.now():%Y-%m-%d}")
        self.playlist_name.setObjectName("sharePlaylistName")
        name_row.addWidget(self.playlist_name, 1)
        export_layout.addLayout(name_row)
        select_row = QHBoxLayout()
        self.select_all = QCheckBox("Select all")
        self.select_all.setObjectName("shareSelectAll")
        self.select_all.setChecked(True)
        self.select_all.setToolTip("Include every ready song in export and send")
        self.select_all.toggled.connect(self._toggle_all_songs)
        select_row.addWidget(self.select_all)
        select_row.addStretch(1)
        export_layout.addLayout(select_row)
        self.songs_list = QListWidget()
        self.songs_list.setObjectName("shareSongsList")
        self.songs_list.setFixedHeight(86)
        self.songs_list.setToolTip("Ready songs to include in the shared playlist")
        self.songs_list.itemChanged.connect(self._song_check_changed)
        export_layout.addWidget(self.songs_list)
        export_buttons = QHBoxLayout()
        self.export_button = QPushButton("Export pack…")
        self.export_button.setObjectName("shareExportButton")
        self.export_button.clicked.connect(self._export_zip)
        export_buttons.addWidget(self.export_button)
        self.send_button = QPushButton("Send to device")
        self.send_button.setObjectName("shareSendButton")
        self.send_button.clicked.connect(self._send_selected)
        export_buttons.addWidget(self.send_button)
        self.cancel_send_button = QPushButton("Cancel send")
        self.cancel_send_button.setObjectName("shareCancelSendButton")
        self.cancel_send_button.clicked.connect(self._cancel_send)
        self.cancel_send_button.setVisible(False)
        export_buttons.addWidget(self.cancel_send_button)
        export_layout.addLayout(export_buttons)
        self.send_progress_bar = QProgressBar()
        self.send_progress_bar.setObjectName("shareSendProgress")
        self.send_progress_bar.setRange(0, 1000)
        self.send_progress_bar.setValue(0)
        self.send_progress_bar.setTextVisible(True)
        self.send_progress_bar.setFormat("%p%")
        self.send_progress_bar.setFixedHeight(16)
        self.send_progress_bar.setVisible(False)
        export_layout.addWidget(self.send_progress_bar)
        devices_row = QHBoxLayout()
        devices_row.addWidget(QLabel("WiFi devices"))
        self.devices_list = QListWidget()
        self.devices_list.setObjectName("shareDevicesList")
        self.devices_list.setFixedHeight(54)
        devices_row.addWidget(self.devices_list, 1)
        self.scan_button = QPushButton("Scan WiFi")
        self.scan_button.setObjectName("shareScanButton")
        self.scan_button.clicked.connect(self._scan)
        devices_row.addWidget(self.scan_button)
        export_layout.addLayout(devices_row)
        body.addWidget(export_card, 3)
        layout.addLayout(body)

        self.activity = QLabel("Ready.")
        self.activity.setObjectName("shareActivity")
        self.activity.setWordWrap(True)
        self.activity.setMaximumHeight(38)
        self.activity.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.activity)

    # -- library helpers -------------------------------------------------

    def _library(self):
        provider = self.library_provider
        return provider() if provider else None

    def _ready_songs(self) -> list[dict]:
        library = self._library()
        if library is None:
            return []
        try:
            return [song for song in library.songs() if song.get("status") == "ready"]
        except Exception:
            return []

    def refresh_songs(self) -> None:
        checked = {
            self.songs_list.item(row).data(Qt.ItemDataRole.UserRole)
            for row in range(self.songs_list.count())
            if self.songs_list.item(row).data(Qt.ItemDataRole.UserRole)
            and self.songs_list.item(row).checkState() == Qt.CheckState.Checked
        }
        select_all = self.select_all.isChecked()
        self.songs_list.blockSignals(True)
        self.songs_list.clear()
        songs = self._ready_songs()
        if not songs:
            item = QListWidgetItem("No ready songs yet. Prepare songs in Local audio tools.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.songs_list.addItem(item)
            self.songs_list.blockSignals(False)
            return
        for song in songs:
            label = str(song.get("title") or song["id"])
            item = QListWidgetItem(label)
            song_id = str(song["id"])
            item.setData(Qt.ItemDataRole.UserRole, song_id)
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
            )
            item.setCheckState(
                Qt.CheckState.Checked
                if select_all or song_id in checked
                else Qt.CheckState.Unchecked
            )
            self.songs_list.addItem(item)
        self.songs_list.blockSignals(False)
        self._sync_select_all()

    def _toggle_all_songs(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        self.songs_list.blockSignals(True)
        for row in range(self.songs_list.count()):
            item = self.songs_list.item(row)
            if item.data(Qt.ItemDataRole.UserRole):
                item.setCheckState(state)
        self.songs_list.blockSignals(False)

    def _song_check_changed(self, item: QListWidgetItem) -> None:
        if not item.data(Qt.ItemDataRole.UserRole):
            return
        self._sync_select_all()

    def _sync_select_all(self) -> None:
        items = [
            self.songs_list.item(row)
            for row in range(self.songs_list.count())
            if self.songs_list.item(row).data(Qt.ItemDataRole.UserRole)
        ]
        if not items:
            return
        all_checked = all(
            item.checkState() == Qt.CheckState.Checked for item in items
        )
        self.select_all.blockSignals(True)
        self.select_all.setChecked(all_checked)
        self.select_all.blockSignals(False)

    def _checked_song_ids(self) -> list[str]:
        result: list[str] = []
        for row in range(self.songs_list.count()):
            item = self.songs_list.item(row)
            song_id = item.data(Qt.ItemDataRole.UserRole)
            if song_id and item.checkState() == Qt.CheckState.Checked:
                result.append(str(song_id))
        return result

    def _selected_peer(self) -> dict | None:
        item = self.devices_list.currentItem()
        if item is None:
            return None
        peer = item.data(Qt.ItemDataRole.UserRole)
        return peer if isinstance(peer, dict) else None

    def _set_activity(self, message: str) -> None:
        self.activity.setText(str(message))

    # -- receive service -------------------------------------------------

    def _receive_handler(self, archive: Path, offer: dict) -> dict:
        library = self._library()
        if library is None:
            raise ValueError("No library is open on this computer.")
        restored = library.restore_backup(archive)
        label = str(offer.get("playlist") or offer.get("filename") or "Playlist")
        message = f"Installed shared playlist '{label}' ({len(restored)} songs)."
        self.receive_finished.emit(True, message)
        return {"songs": list(restored), "playlist": label}

    def _start_service(self) -> bool:
        self._stop_service()
        service = ShareService(
            port=self._requested_port,
            discovery_port=self._requested_discovery_port,
            receive_handler=self._receive_handler,
            on_event=self.event_message.emit,
            device_name=self.device_name,
            playlist_count=lambda: len(self._ready_songs()),
        )
        try:
            service.start()
        except OSError as error:
            self._last_error = (
                f"Share service unavailable on {local_ip()}:{self._requested_port} — {error}"
            )
            return False
        self.service = service
        self._last_error = ""
        return True

    def _stop_service(self) -> None:
        if self.service is not None:
            self.service.stop()
            self.service = None

    def _toggle(self, enabled: bool) -> None:
        if enabled:
            if not self._start_service():
                self.enabled.blockSignals(True)
                self.enabled.setChecked(False)
                self.enabled.blockSignals(False)
                self.settings.setValue("share/enabled", False)
            else:
                self.settings.setValue("share/enabled", True)
        else:
            self._stop_service()
            self.settings.setValue("share/enabled", False)
        self._sync_view()

    def _sync_view(self) -> None:
        if self.service is not None and self.service.running:
            ip = local_ip()
            port = self.service.port
            discovery_port = self.service.discovery_port
            self.ip_value.setText(ip)
            self.port_value.setText(str(port))
            self.discovery_port_value.setText(str(discovery_port))
            message = (
                f"ON · Listening on {ip}:{port} · UDP discovery {discovery_port} · "
                f"{SHARE_PROTOCOL_LABEL} · ready to receive playlists"
            )
            if self._last_error:
                message += f" · {self._last_error}"
            self.status.setText(message)
            if self.device_value.text() != self.device_name:
                self.device_value.setText(self.device_name)
        elif self.enabled.isChecked() and self._last_error:
            self.status.setText(self._last_error)
            self.port_value.setText(str(self._requested_port))
            self.discovery_port_value.setText(str(self._requested_discovery_port))
        else:
            self.ip_value.setText(local_ip())
            self.port_value.setText(str(self._requested_port))
            self.discovery_port_value.setText(str(self._requested_discovery_port))
            self.status.setText("OFF · WiFi playlist receiving is disabled.")

    def _on_receive_finished(self, ok: bool, message: str) -> None:
        self._set_activity(message)
        if ok:
            self._refresh_library()

    def _refresh_library(self) -> None:
        callback = self.library_changed
        if callback:
            try:
                callback()
            except Exception:
                pass
        self.refresh_songs()
        self._sync_view()

    # -- discovery -------------------------------------------------------

    def _scan(self) -> None:
        if self._scanning:
            return
        self._scanning = True
        self.scan_button.setEnabled(False)
        self._set_activity("Scanning the local WiFi for Rhythmokie devices…")
        port = self._requested_discovery_port
        sender_id = self.service.device_id if self.service is not None else None
        threading.Thread(
            target=self._scan_worker,
            args=(port, sender_id),
            name="rhythmokie-share-scan",
            daemon=True,
        ).start()

    def _scan_worker(self, port: int, sender_id: str | None) -> None:
        try:
            peers = discover_peers(
                discovery_port=port,
                timeout=2.5,
                sender_id=sender_id,
                sender_name=self.device_name,
                tcp_scan=True,
            )
        except Exception:
            peers = []
        self.scan_finished.emit(peers)

    def _on_scan_finished(self, peers: list) -> None:
        self._scanning = False
        self.scan_button.setEnabled(True)
        self.peers = list(peers)
        self.devices_list.clear()
        if not self.peers:
            item = QListWidgetItem("No devices found on this WiFi")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.devices_list.addItem(item)
            self._set_activity(
                "No Rhythmokie devices found. Same WiFi/subnet ဖြစ်ကြောင်း၊ device ရဲ့ "
                "Share tab ON ဖြစ်ကြောင်း၊ iPad ရဲ့ Local Network permission "
                "(Settings → Privacy & Security → Local Network) နဲ့ router ရဲ့ "
                "Guest WiFi / AP-client isolation မပိတ်ထားကြောင်း စစ်ပါ။"
            )
            return
        for peer in self.peers:
            label = (
                f"{peer.get('name', 'Rhythmokie')} — "
                f"{peer.get('address') or peer.get('host')}:{peer.get('port')} "
                f"({peer.get('platform', 'unknown')})"
            )
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, peer)
            self.devices_list.addItem(item)
        self.devices_list.setCurrentRow(0)
        self._set_activity(f"Found {len(self.peers)} Rhythmokie device(s) on this WiFi.")

    # -- export / send / import -----------------------------------------

    def _export_zip(self) -> None:
        if self._exporting or self._sending:
            return
        library = self._library()
        if library is None:
            self._set_activity("No library is open.")
            return
        song_ids = self._checked_song_ids()
        if not song_ids:
            self._set_activity("Select at least one ready song to export.")
            return
        name = self.playlist_name.text().strip() or "Rhythmokie Playlist"
        safe_name = "".join(
            character if character.isalnum() or character in " -_" else "_"
            for character in name
        ).strip() or "Rhythmokie Playlist"
        default_path = library.root.parent / f"{safe_name}.rkpack"
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export playlist pack",
            str(default_path),
            "Rhythmokie playlist (*.rkpack);;ZIP archive (*.zip)",
        )
        if not filename:
            return
        self._exporting = True
        self.export_button.setEnabled(False)
        self.send_button.setEnabled(False)
        self.send_progress_bar.setRange(0, 0)
        self.send_progress_bar.setVisible(True)
        self._set_activity(f"Preparing playlist pack for {Path(filename).name}…")
        threading.Thread(
            target=self._export_worker,
            args=(library, Path(filename), song_ids, name),
            name="rhythmokie-share-export",
            daemon=True,
        ).start()

    def _export_worker(
        self,
        library,
        destination: Path,
        song_ids: list[str],
        name: str,
    ) -> None:
        try:
            saved = export_playlist_pack(
                library,
                destination,
                song_ids=song_ids,
                playlist_name=name,
                status=lambda message: self.send_status.emit(message),
            )
            message = (
                f"Exported {len(song_ids)} song(s) to {saved.name} "
                f"({saved.stat().st_size / (1024 * 1024):.1f} MB)."
            )
            self.export_finished.emit(True, message)
        except Exception as error:
            self.export_finished.emit(False, f"Cannot export playlist: {error}")

    def _on_export_finished(self, ok: bool, message: str) -> None:
        self._exporting = False
        self.export_button.setEnabled(True)
        self.send_button.setEnabled(not self._sending)
        self.send_progress_bar.setRange(0, 1000)
        self.send_progress_bar.setValue(1000 if ok else 0)
        self.send_progress_bar.setVisible(ok)
        self._set_activity(message)

    def _send_selected(self) -> None:
        if self._sending or self._exporting:
            return
        library = self._library()
        if library is None:
            self._set_activity("No library is open.")
            return
        song_ids = self._checked_song_ids()
        if not song_ids:
            self._set_activity("Select at least one ready song to send.")
            return
        peer = self._selected_peer()
        if peer is None:
            self._set_activity("Scan WiFi and select a Rhythmokie device first.")
            return
        host = str(peer.get("address") or peer.get("host") or "")
        port = peer.get("port")
        if not host or not isinstance(port, int):
            self._set_activity("The selected device has no valid address.")
            return
        name = self.playlist_name.text().strip() or "Rhythmokie Playlist"
        self._sending = True
        self._send_cancel = threading.Event()
        self._send_label = f"'{name}' → {peer.get('name', host)}"
        self.send_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self.cancel_send_button.setEnabled(True)
        self.cancel_send_button.setVisible(True)
        self.send_progress_bar.setRange(0, 1000)
        self.send_progress_bar.setValue(0)
        self.send_progress_bar.setVisible(True)
        self._set_activity(f"Preparing {self._send_label}…")
        threading.Thread(
            target=self._send_worker,
            args=(library, song_ids, name, host, port, self._send_cancel),
            name="rhythmokie-share-send",
            daemon=True,
        ).start()

    def _cancel_send(self) -> None:
        if not self._sending:
            return
        self._send_cancel.set()
        self.cancel_send_button.setEnabled(False)
        self._set_activity("Cancelling send…")

    def _send_worker(
        self,
        library,
        song_ids: list[str],
        name: str,
        host: str,
        port: int,
        cancel_event: threading.Event,
    ) -> None:
        temporary = Path(
            tempfile.mkdtemp(prefix=".share-send-", dir=str(library.root))
        )
        try:
            def report(message: str) -> None:
                if cancel_event.is_set():
                    raise ShareError("Send cancelled.")
                self.send_status.emit(message)

            report(f"Preparing playlist pack for {host}:{port} ({len(song_ids)} song(s))…")
            pack = export_playlist_pack(
                library,
                temporary / "playlist.rkpack",
                song_ids=song_ids,
                playlist_name=name,
                status=report,
            )
            if cancel_event.is_set():
                raise ShareError("Send cancelled.")
            self.send_status.emit(
                f"Sending {self._send_label} ({pack.stat().st_size / (1024 * 1024):.1f} MB)…"
            )
            result = send_pack(
                host,
                port,
                pack,
                playlist_name=name,
                sender_name=self.device_name,
                progress=lambda sent, total: self.send_progress.emit(sent, total),
                cancel_event=cancel_event,
            )
            songs = result.get("songs") or []
            message = (
                f"Sent '{name}' to {host}:{port} "
                f"({len(songs) if isinstance(songs, list) else len(song_ids)} songs installed)."
            )
            self.send_finished.emit(True, message)
        except Exception as error:
            message = (
                "Send cancelled."
                if cancel_event.is_set()
                else f"Cannot send playlist: {error}"
            )
            self.send_finished.emit(False, message)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)

    def _on_send_progress(self, sent: int, total: int) -> None:
        if total <= 0:
            return
        percent = max(0, min(1000, int(sent * 1000 / total)))
        self.send_progress_bar.setValue(percent)
        self._set_activity(
            f"Sending {self._send_label} · {sent / (1024 * 1024):.1f} / "
            f"{total / (1024 * 1024):.1f} MB ({percent / 10:.0f}%)"
        )

    def _on_send_finished(self, ok: bool, message: str) -> None:
        self._sending = False
        self.send_button.setEnabled(True)
        self.export_button.setEnabled(True)
        self.cancel_send_button.setEnabled(False)
        self.cancel_send_button.setVisible(False)
        if ok:
            self.send_progress_bar.setRange(0, 1000)
            self.send_progress_bar.setValue(1000)
        else:
            self.send_progress_bar.setVisible(False)
        self._set_activity(message)

    def _import_zip(self) -> None:
        library = self._library()
        if library is None:
            self._set_activity("No library is open.")
            return
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Import shared playlist pack",
            str(library.root.parent),
            "Rhythmokie playlist (*.rkpack *.zip);;All files (*)",
        )
        if not filename:
            return
        try:
            restored = library.restore_backup(Path(filename))
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            self._set_activity(f"Cannot import playlist: {error}")
            return
        self._set_activity(f"Imported playlist from {Path(filename).name} ({len(restored)} songs).")
        self._refresh_library()

    def shutdown(self) -> None:
        self._stop_service()
        if self.enabled.isChecked():
            self.settings.setValue("share/enabled", True)
