"""About tab: complete Rhythmokie usage guide and planned hardware mixer notes."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class AboutTab(QWidget):
    """In-app manual: creator, features, workflow and future mixer roadmap."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 8)
        layout.setSpacing(10)
        title = QLabel("About Rhythmokie · သီချင်းဆိုဖို့ အသုံးပြုနည်း")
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
            "Audio ကို server ပေါ် upload မလုပ်ပြီး user computer ပေါ်မှာပဲ သိမ်းပါတယ်။"
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        sections = [
            (
                "1 · Setup နဲ့ သီချင်းထည့်ခြင်း",
                "အရင် Ubuntu 22.04/26.04 Docker builder image နဲ့ AppImage ထုတ်ပြီး FFmpeg နဲ့ "
                "curl ကို install ထားပါ။ App ဖွင့်တာနဲ့ default library က "
                "~/Music/Rhythmokie/library ဖြစ်ပြီး Choose folder နဲ့ ပြောင်းနိုင်ပါတယ်။ "
                "YouTube queue & library tab မှာ video link တွေကို တစ်ကြောင်းတစ်ခုထည့်ပြီး "
                "Add to queue နှိပ်ပါ။ Start / Resume နဲ့ စတင်၊ Pause after current နဲ့ "
                "လက်ရှိသီချင်းပြီးမှ ရပ်၊ Cancel current နဲ့ ရပ်နိုင်ပါတယ်။ "
                "Retry selected နဲ့ failed/cancelled သီချင်းကို ပြန်စနိုင်ပြီး Skip queued က "
                "မလုပ်ချင်တဲ့ queued သီချင်းကို ဖယ်ပေးပါတယ်။",
            ),
            (
                "2 · Local audio နဲ့ processing",
                "Local audio tools tab မှာ Open song နဲ့ MP3/WAV/FLAC/M4A/OGG စတဲ့ file ရွေးပြီး "
                "Export folder သတ်မှတ်ကာ Prepare song နှိပ်ပါ။ Download၊ vocal separation၊ "
                "mode render နဲ့ chord analysis တစ်ခုချင်းစီရဲ့ processing percentage ကို "
                "progress bar နဲ့ status မှာ ဂဏန်းအတိအကျ ပြပါတယ်။ သီချင်းဖွင့်/play လုပ်ချိန်မှာ "
                "equalizer visualizer ကို main window နဲ့ chord/lyrics window နှစ်ခုလုံးမှာ တွေ့ရပါတယ်။ "
                "Queue က တစ်ကြိမ်တစ်ပုဒ်ပဲ run ပြီး သီချင်းဆိုနေစဉ်မှာလည်း နောက်ခံ processing "
                "ဆက်လုပ်နိုင်ပါတယ်။",
            ),
            (
                "3 · Lyrics နဲ့ chords link / timing sync",
                "မြန်မာ သီချင်း စာသား/chord ရှာရန် က https://studiomaj7.com ကိုလည်းကောင်း၊ "
                "English သီချင်း စာသား/chord ရှာရန် က https://www.chordie.com ကိုလည်းကောင်း "
                "ဖွင့်ပေးပါတယ်။ သီချင်းကို Sing selected နဲ့ဖွင့်ပြီး optional link field မှာ "
                "https://studiomaj7.com/songs/2156/ သို့မဟုတ် "
                "https://www.chordie.com/source-songs/6721409/ လို URL ထည့်ကာ "
                "Load chords / lyrics နှိပ်ပါ။ မူရင်း chord/lyrics နဲ့ AI chord timeline ကို "
                "ခွဲပြပြီး လက်ရှိ chord နှစ်ခုလုံးကို animate လုပ်ပါတယ်။ Fit / Ctrl+0 နဲ့ "
                "စာမျက်နှာတစ်ခုလုံးကို အငြိမ်ကြည့်နိုင်သလို Ctrl+wheel / pinch / zoom buttons "
                "နဲ့ ချဲ့ပြီး scroll လုပ်နိုင်ပါတယ်။ စာကြောင်းရွေးကာ လက်ရှိအချိန်နဲ့ sync လုပ်နိုင်ပြီး "
                "Lyrics → Load lyrics နဲ့ ကိုယ်ပိုင် TXT/LRC ထည့်နိုင်ပါတယ်။ "
                "AI chords only က ဆက်စပ်ထားတဲ့ sheet ကို ဖယ်ပေးပါတယ်။",
            ),
            (
                "4 · Playback နဲ့ stem controls",
                "Play/Pause နဲ့ ခဏရပ်/ဆက်ဖွင့်နိုင်ပြီး Stop က အစအချိန်ပြန်ထားပါတယ်။ "
                "Space နဲ့ Play/Pause၊ time slider နဲ့ seek လုပ်နိုင်ပါတယ်။ "
                "Spleeter 2stems (default CPU) သီချင်းမှာ Vocals နဲ့ Instrumental ကို on/off "
                "လုပ်နိုင်ပြီး XLANCE MSR Multi-track သီချင်းမှာ Vocals, Guitar, Keys, Synth, "
                "Bass, Drums, Percussion, Orchestra, Other/Remainder တွေကို တစ်ခုချင်း on/off "
                "လုပ်နိုင်ပါတယ်။ Vocal: On/Off နဲ့ Rhythm: On/Off က older two-role practice mode "
                "တွေအတွက်ဖြစ်ပါတယ်။ Toggle ပြောင်းလဲချိန်မှာ သီချင်းကို အစပြန်မစဘဲ "
                "လက်ရှိအချိန်ကနေ ဆက်ဖွင့်ပေးပါတယ်။",
            ),
            (
                "5 · CPU/GPU models",
                "Default Spleeter 2stems က ONNX Runtime CPU ပေါ်မှာ vocal ကိုဖယ်ပြီး "
                "Vocals နဲ့ Instrumental stem နှစ်ခုသာ ထုတ်ပါတယ်။ TensorFlow/Spleeter Python "
                "package ထပ်မလိုပါ။ XLANCE MSR Multi-track (8 stems) နဲ့ Vocals-only models ကို "
                "NVIDIA CUDA GPU ရှိရင်ရွေးနိုင်ပြီး ဒီ mode နှစ်ခုလုံးက CUDA ကို မဖြစ်မနေလိုပါတယ်။ "
                "CPU fallback မရှိဘဲ CUDA မရှိရင် clear error ပြပါတယ်။ CPU-only စက်တွေအတွက် "
                "Spleeter 2stems ကို ဆက်သုံးပါ။",
            ),
            (
                "6 · Audio output နဲ့ Headphone + Speaker တစ်ပြိုင်တည်း",
                "Playback area က Audio output 1 နဲ့ Audio output 2 ကို ရွေးနိုင်ပါတယ်။ "
                "Audio output 1 က primary device ဖြစ်ပြီး Audio output 2 ကို Off မဟုတ်ဘဲ "
                "အခြား device (ဥပမာ speaker သို့မဟုတ် headphone) ရွေးထားရင် နှစ်ခုလုံးကို "
                "တစ်ပြိုင်တည်း output ပို့ပါတယ်။ Device တစ်ခုချင်းစီအတွက် Volume slider ရှိပြီး "
                "Volume slider က master volume ဖြစ်ပါတယ်။ ရွေးထားတဲ့ device တွေကို QSettings မှာ "
                "မှတ်ထားပြီး USB/Bluetooth device ဖြစ်လာရင် refresh လုပ်ပါတယ်။ "
                "Headphone နဲ့ speaker ကို room တစ်ခုတည်းမှာ တစ်ပြိုင်တည်းဖွင့်ရင် acoustic echo "
                "ဖြစ်နိုင်သလို Bluetooth speaker က latency ပိုနိုင်ပါတယ်။ Internal mixer က "
                "shared PCM block တစ်ခုတည်းကို device တွေဆီ ပို့ပြီး QAudioSink buffer နဲ့ "
                "ချိန်ညှိထားပါတယ်။",
            ),
            (
                "7 · WiFi Stream နဲ့ Android client",
                "WiFi Stream tab က lyrics၊ chords နဲ့ playback state ကို တူညီတဲ့ WiFi ပေါ်က "
                "Android client တွေဆီ HTTP + SSE (JSON) နဲ့ ပို့ပါတယ်။ Default ON ဖြစ်ပြီး "
                "checkbox နဲ့ OFF လုပ်နိုင်ပါတယ်။ Default port က 8765 ဖြစ်ပြီး tab မှာ IP, port, "
                "protocol နဲ့ QR ကို ပြထားပါတယ်။ QR ကို android_client_app/ ထဲက Kotlin "
                "Android client က scan ဖတ်ပြီး /events သို့မဟုတ် /state ကနေ လက်ရှိ chord, "
                "လက်ရှိ lyric line နဲ့ playback time ကို real time ရယူပါတယ်။ Computer firewall "
                "မှာ TCP 8765 (သို့မဟုတ် ပြောင်းထားတဲ့ port) ကို ဖွင့်ထားပါ။ "
                "Android debug APK ကို android_client_app/scripts/build_debug_apk.sh နဲ့ "
                "romrobotics/android_app_builder:ubuntu22.04 image သုံးကာ ထုတ်နိုင်ပါတယ်။",
            ),
            (
                "8 · Data backup, privacy နဲ့ offline အသုံးပြုခြင်း",
                "Data backup က library database၊ သီချင်း audio၊ AI output WAV၊ lyrics၊ original/AI "
                "chords နဲ့ sync points အားလုံးကို ZIP တစ်ခုတည်းသိမ်းပြီး Restore backup နဲ့ "
                "သီချင်းအမည် folder တွေနဲ့အတူ ပြန်ယူနိုင်ပါတယ်။ Backup/Restore မလုပ်ခင် "
                "queue processing ပြီးဆုံးအောင် စောင့်ပါ။ User data နဲ့ model cache တွေကို "
                "Docker/AppImage/Windows ZIP ထဲ မထည့်ဘဲ computer ပေါ်မှာပဲ သိမ်းပါတယ်။ "
                "Ready ဖြစ်ပြီးသားသီချင်းတွေကို internet မလိုဘဲ offline ပြန်ဖွင့်နိုင်ပါတယ်။",
            ),
            (
                "9 · Build / packaging",
                "Ubuntu 22.04 (.rom_docker/Dockerfile) နဲ့ Ubuntu 26.04 "
                "(.rom_docker/Dockerfile.ubuntu26) builder images နှစ်ခုလုံးကနေ Linux AppImage "
                "ထုတ်နိုင်သလို Windows portable ZIP ကို native Windows ပေါ်မှာ build လုပ်နိုင်ပါတယ်။ "
                "Packaged app ထဲမှာ Spleeter CPU weights (~78.6 MB) နဲ့ XLANCE MSR GPU weights "
                "(~1.64 GB) ပါဝင်ပါတယ်။",
            ),
            (
                "10 · နောင်ကျရန် Special hardware mixer နဲ့ Recording",
                "Audio engine ကို shared PCM mixer + multi-output bus အနေနဲ့ စီစဉ်ထားပြီး "
                "နောင်ကျရင် USB audio interface၊ multichannel mixer သို့မဟုတ် special hardware "
                "device တွေ တပ်ပြီး input channel တစ်လိုင်းချင်းစီ (ဥပမာ vocal mic, guitar, "
                "line-in) ကို app ထဲ mixer channel အဖြစ် ထည့်နိုင်အောင် ချဲ့ထွင်ရန် "
                "architecture ပြင်ဆင်ထားပါတယ်။ Channel တစ်ခုချင်းစီအတွက် gain, mute, solo, "
                "pan/monitor routing နဲ့ latency monitoring ထားနိုင်မယ်။ ထို့အပြင် master bus "
                "output ကို recording bus အဖြစ် tap လုပ်ပြီး stereo/multitrack WAV recording "
                "လုပ်နိုင်မယ့် လမ်းကြောင်းလည်း စီစဉ်ထားပါတယ်။ လက်ရှိ version မှာ playback "
                "file/stem mixer နဲ့ Headphone + Speaker တစ်ပြိုင်တည်း output ကို အသုံးပြုနိုင်ပြီး "
                "hardware input/recording feature သည် နောက်ထပ် development phase ဖြစ်ပါတယ်။",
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
