"""Support tab: one-button GPU Support Pack download with progress and verification."""

from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rhythmokie import support


class _DownloadWorker(QObject):
    progress = Signal(str, float)
    finished = Signal(bool, str)

    def __init__(self, url: str, sha256: str, size: int):
        super().__init__()
        self.url = url
        self.sha256 = sha256
        self.size = size

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            result = support.download_and_install(
                self.url,
                self.sha256,
                expected_size=self.size,
                progress=lambda stage, percent: self.progress.emit(stage, percent),
            )
            self.finished.emit(True, str(result.get("message", "GPU Support Pack installed.")))
        except Exception as error:  # noqa: BLE001 - show download/verification errors in UI
            self.finished.emit(False, str(error))


class SupportTab(QWidget):
    """Download and verify the OS-specific GPU Support Pack."""

    gpu_ready_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._downloading = False
        self._worker: _DownloadWorker | None = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 6)
        layout.setSpacing(6)
        title = QLabel("Support · GPU Support Pack")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        layout.addWidget(title)
        warning = QLabel("Nvidia card ရှိမှ Download ပြုလုပ်ရန်ဖြစ်ပါသည်။")
        warning.setObjectName("supportWarning")
        warning.setWordWrap(True)
        warning.setStyleSheet("font-size: 12px; font-weight: 600;")
        layout.addWidget(warning)
        self.platform_label = QLabel()
        self.platform_label.setObjectName("supportPlatform")
        self.platform_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.platform_label)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.setSpacing(6)
        description = QLabel(
            "ZIP တစ်ခုတည်းထဲမှာ XLANCE MSR models 8 ခုနဲ့ NVIDIA CUDA runtime wheels အားလုံး "
            "ပါပါတယ်။ Download လုပ်ပြီး checksum အောင်မြင်မှ GPU models နှစ်ခုကို "
            "YouTube queue & library tab နဲ့ Local audio tools မှာ ရွေးနိုင်ပါမယ်။ "
            "NVIDIA GPU နဲ့ driver မရှိရင် GPU mode ကို မဖွင့်ပါဘူး။"
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 12px;")
        card_layout.addWidget(description)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self._bars: dict[str, QProgressBar] = {}
        self._percents: dict[str, QLabel] = {}
        rows = (
            ("download", "Download ZIP"),
            ("models", "Models (8 XLANCE MSR)"),
            ("driver", "NVIDIA CUDA Driver"),
        )
        for row, (key, label) in enumerate(rows):
            grid.addWidget(QLabel(label), row, 0)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(True)
            bar.setFormat("%p%")
            bar.setObjectName(f"support_{key}_bar")
            grid.addWidget(bar, row, 1)
            percent = QLabel("0%")
            percent.setObjectName(f"support_{key}_percent")
            percent.setMinimumWidth(48)
            percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(percent, row, 2)
            self._bars[key] = bar
            self._percents[key] = percent
        self.download_bar = self._bars["download"]
        self.models_bar = self._bars["models"]
        self.driver_bar = self._bars["driver"]
        self.download_percent = self._percents["download"]
        self.models_percent = self._percents["models"]
        self.driver_percent = self._percents["driver"]
        grid.setColumnStretch(1, 1)
        card_layout.addLayout(grid)

        self.status_label = QLabel()
        self.status_label.setObjectName("supportStatus")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card_layout.addWidget(self.status_label)

        self.download_button = QPushButton("Download GPU Support Pack")
        self.download_button.setObjectName("primary")
        self.download_button.setMinimumHeight(36)
        self.download_button.clicked.connect(self.download)
        card_layout.addWidget(self.download_button)
        layout.addWidget(card)
        hint = QLabel(
            "Download အောင်မြင်ပြီး SHA-256 checksum နဲ့ models/driver files အားလုံး စစ်ဆေးပြီးမှ "
            "GPU option ကို ဖွင့်ပေးပါတယ်။ Pack ကို user data folder ထဲမှာပဲ သိမ်းထားပါတယ်။"
        )
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size: 12px;")
        layout.addWidget(hint)
        layout.addStretch(1)

    def set_progress(self, stage: str, percent: float) -> None:
        value = max(0.0, min(100.0, float(percent)))
        if stage not in self._bars:
            return
        self._bars[stage].setValue(round(value))
        self._percents[stage].setText(f"{value:.0f}%")

    def _reset_progress(self) -> None:
        for key in ("download", "models", "driver"):
            self.set_progress(key, 0.0)

    def _set_all_complete(self) -> None:
        for key in ("download", "models", "driver"):
            self.set_progress(key, 100.0)

    def refresh(self) -> None:
        info = support.status()
        self.platform_label.setText(
            f"Target: {info['label']} · {'GPU ready' if info['ready'] else 'GPU not ready'}"
        )
        if info["installed"]:
            self._set_all_complete()
            self.download_button.setText("Re-download GPU Support Pack")
        else:
            self.download_button.setText("Download GPU Support Pack")
        self.status_label.setText(str(info["message"]))
        self.download_button.setEnabled(not self._downloading)

    def download(self) -> bool:
        if self._downloading:
            return False
        entry = support.config_for()
        url = str(entry.get("url") or "")
        sha256 = str(entry.get("sha256") or "")
        if not url:
            self.status_label.setText(
                "GPU Support Pack download link မသတ်မှတ်ရသေးပါ။ "
                "Google Drive link ကို app configuration မှာ ထည့်ရပါမယ်။"
            )
            return False
        if not sha256:
            self.status_label.setText("GPU Support Pack SHA-256 checksum မသတ်မှတ်ရသေးပါ။")
            return False
        self._reset_progress()
        self._downloading = True
        self.download_button.setEnabled(False)
        self.status_label.setText("Downloading GPU Support Pack…")
        self._worker = _DownloadWorker(url, sha256, int(entry.get("size") or 0))
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()
        return True

    def _on_progress(self, stage: str, percent: float) -> None:
        self.set_progress(stage, percent)
        if stage == "download":
            self.status_label.setText(f"Downloading GPU Support Pack… {percent:.0f}%")
        elif stage in ("models", "driver"):
            label = "Models" if stage == "models" else "NVIDIA CUDA Driver"
            self.status_label.setText(f"Verifying and installing {label}… {percent:.0f}%")
        elif stage == "status":
            self.status_label.setText("Finalizing GPU Support Pack…")

    def _on_finished(self, ok: bool, message: str) -> None:
        self._downloading = False
        self._worker = None
        if ok:
            self._set_all_complete()
            self.refresh()
            self.status_label.setText(message)
            self.gpu_ready_changed.emit()
        else:
            self.status_label.setText(f"Download failed: {message}")
            self.download_button.setEnabled(True)
            self.gpu_ready_changed.emit()
