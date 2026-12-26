"""About tab: creator, AI model/GPU/CPU notes and WiFi stream summary."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class AboutTab(QWidget):
    """Short in-app explanation of creator, models and streaming."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 8)
        layout.setSpacing(10)
        title = QLabel("About Rhythmokie")
        title.setStyleSheet("font-size: 20px; font-weight: 700;")
        layout.addWidget(title)
        company = QLabel("Created by R O M  D Y N A M I C S  Co.,Ltd")
        company.setObjectName("aboutCompany")
        company.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        company.setStyleSheet("font-size: 16px; font-weight: 600;")
        layout.addWidget(company)
        intro = QLabel(
            "Rhythmokie သည် သီချင်းတွေကို local မှာ vocal/instrument stem ခွဲပြီး "
            "chords နဲ့ lyrics ကို ကြည့်ဆိုနိုင်တဲ့ desktop practice studio ဖြစ်ပါတယ်။ "
            "Audio ကို server ပေါ် upload မလုပ်ပါ။"
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        sections = [
            (
                "CPU model · default",
                "Default က Spleeter 2stems ဖြစ်ပြီး ONNX Runtime CPU ပေါ်မှာ run ပါတယ်။ "
                "Low-spec/mobile-friendly ဖြစ်အောင် vocal ကိုဖယ်ပြီး Vocals နဲ့ "
                "Instrumental stem နှစ်ခုသာ ထုတ်ပါတယ်။ TensorFlow/Spleeter Python "
                "package ထပ်မလိုပါ။",
            ),
            (
                "GPU models · optional",
                "XLANCE MSR Multi-track (8 stems) နဲ့ XLANCE MSR Vocals-only models ကို "
                "NVIDIA CUDA GPU ရှိရင်ရွေးနိုင်ပါတယ်။ ဒီ mode နှစ်ခုလုံးက CUDA ကို "
                "မဖြစ်မနေလိုပြီး CPU fallback မရှိပါ။ CUDA မရှိရင် clear error ပြပြီး "
                "CPU-only စက်တွေအတွက် Spleeter 2stems ကို ဆက်သုံးပါ။",
            ),
            (
                "WiFi streaming · Android clients",
                "WiFi Stream tab က lyrics၊ chords နဲ့ playback state ကို တူညီတဲ့ WiFi "
                "ပေါ်က Android client တွေဆီ HTTP + SSE (JSON) နဲ့ ပို့ပါတယ်။ Default "
                "ON ဖြစ်ပြီး tab ထဲက checkbox နဲ့ OFF လုပ်နိုင်ပါတယ်။ IP, port နဲ့ "
                "protocol ပါတဲ့ QR ကို client app က scan ဖတ်ပြီး /events သို့မဟုတ် "
                "/state ကနေ လက်ရှိ chord, လက်ရှိ lyric line နဲ့ playback time ကို "
                "အလိုအလျောက် ချိတ်ဆက်ရယူနိုင်ပါတယ်။",
            ),
            (
                "Build / packaging",
                "Ubuntu 22.04 နဲ့ Ubuntu 26.04 builder images နှစ်ခုလုံးကနေ Linux AppImage "
                "ထုတ်နိုင်သလို Windows portable ZIP ကို native Windows ပေါ်မှာ build "
                "လုပ်နိုင်ပါတယ်။ Packaged app ထဲမှာ Spleeter CPU နဲ့ XLANCE MSR GPU "
                "weights တွေပါဝင်ပါတယ်။",
            ),
        ]
        for heading, body in sections:
            card = QFrame()
            card.setObjectName("card")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 10, 14, 10)
            card_layout.setSpacing(4)
            title_label = QLabel(heading)
            title_label.setStyleSheet("font-weight: 700;")
            card_layout.addWidget(title_label)
            body_label = QLabel(body)
            body_label.setWordWrap(True)
            body_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            card_layout.addWidget(body_label)
            layout.addWidget(card)
        layout.addStretch(1)
