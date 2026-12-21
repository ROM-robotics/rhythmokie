# Docker builder image တည်ဆောက်နည်း

Repository root မှာ အောက်က **docker build တစ်ကြိမ်** လုပ်ပါ။ Docker Engine running
ဖြစ်ရပြီး Linux x86_64 CPU image အတွက် internet နဲ့ disk space GB အများအပြား လိုပါတယ်။

```bash
docker build --network host \
  --file .rom_docker/Dockerfile \
  --tag romrobotics/rhythmokie-builder:22.04 .
```

ဒီ command က container image ပဲ တည်ဆောက်ပါတယ်။ AppImage မထုတ်သေးပါ။ Image ပြီးသွားရင်
[02_how_to_build_app.md](02_how_to_build_app.md) အတိုင်း ကိုယ်တိုင် AppImage ထုတ်နိုင်ပါတယ်။

## Image ထဲမှာ ကြိုတင်ပြင်ဆင်ထားမယ့်အရာများ

| အရာ | ပါဝင်မည့်အရာ / နေရာ |
| --- | --- |
| Python | Ubuntu 22.04 / Python 3.10၊ `/opt/venv` virtual environment |
| App modules | PySide6, numpy, soundfile, librosa, yt-dlp နဲ့ transitive dependencies |
| AI modules | Demucs 4.0.1၊ Torch/Torchaudio 2.5.1 CPU၊ faster-whisper 1.2.1 နဲ့ CTranslate2 |
| Build tools | PyInstaller 6.18.0၊ pip/setuptools/wheel၊ compiler၊ patchelf/binutils |
| System resources | FFmpeg/ffprobe၊ Qt runtime libraries၊ Padauk မြန်မာ fonts |
| Vocal models | `htdemucs` နဲ့ `htdemucs_ft` ensemble weights |
| Guitar models | `htdemucs_6s` နဲ့ lead/rhythm guitar role checkpoint |
| Whisper | `Systran/faster-whisper-small` multilingual model၊ pinned revision |
| AppImage tools | `appimagetool-x86_64.AppImage` နဲ့ `runtime-x86_64` |

Python modules အားလုံးကို **image build လုပ်ချိန်မှာပဲ** install လုပ်ပြီး AI weights တွေကိုလည်း
အဲဒီအချိန်မှာ download လုပ်ပါတယ်။ AppImage ထုတ်ချိန်မှာ pip install၊ venv ဆောက်ခြင်းနဲ့
model/tool downloads တွေ ထပ်မလုပ်ပါ။ Image build အဆုံးမှာ runtime modules၊ Qt နဲ့ cached AI
models အားလုံးကို load စစ်ပါတယ်။ CUDA/GPU libraries မပါဘဲ CPU image ဖြစ်ပါတယ်။

Model catalog က [models.json](models.json) မှာပါ။ Image ထဲမှာ—

- `/opt/venv/installed-packages.txt` — install ဖြစ်ခဲ့သော module versions အတိအကျ။
- `/opt/rhythmokie-assets/models/` — AI model weights အားလုံး။
- `/opt/rhythmokie-assets/tools/` — AppImage tool/runtime။
- `/opt/rhythmokie-assets/builder.json` — source dependency/model inputs နဲ့ tool checksums။

Versions ကြည့်ရန်—

```bash
docker run --rm romrobotics/rhythmokie-builder:22.04 \
  cat /opt/venv/installed-packages.txt
```

## Source နဲ့ user data

Image ထဲကို application source snapshot နဲ့ build helpers ပဲ copy လုပ်ပါတယ်။ **User ရဲ့
lyrics၊ chords၊ song library၊ downloaded song files နဲ့ database ကို image ထဲ မထည့်ပါ။**
အဲဒီ data တွေက user computer ပေါ်မှာပဲ ရှိပါတယ်။ AI model weights ကတော့ image ထဲမှာ ပါပါတယ်။

AppImage build မှာ repository source ကို `/workspace` မှာ mount လုပ်ပြီး လက်ရှိ code ကို
အသစ် package လုပ်ပါတယ်။ UI/source code ပဲပြောင်းရင် image ပြန် build မလိုပါ။
`pyproject.toml`၊ build requirements၊ model catalog သို့မဟုတ် guitar model definition ပြောင်းရင်
image ပြန် build ပါ။ Build script က source inputs ကို image manifest နဲ့ နှိုင်းယှဉ်ပြီး
မကိုက်တဲ့ image ကို အသုံးမပြုဘဲ ရှင်းလင်းတဲ့ error နဲ့ ရပ်ပါမယ်။

Dockerfile/system packages ပြောင်းရင်လည်း အပေါ်က `docker build` command ကို ပြန်လုပ်ပါ။
Docker က မပြောင်းတဲ့ layers ကို cache ပြန်သုံးပါတယ်။ `download.pytorch.org` DNS error ဖြစ်ရင်
host မှာ `getent hosts download.pytorch.org` နဲ့ network/DNS စစ်ပြီး ပြန် build ပါ။
ဒီ DNS error က Torch version မရှိတဲ့ error မဟုတ်ပါ။

## AppImage tool download မှာ connection ပြတ်သွားရင်

`build_tools.py` မှာ `Connection reset by peer` ဖြစ်တာက AppImage tool/runtime download
connection ပြတ်သွားတာပါ။ Tool download ကို ၅ ကြိမ်အထိ retry လုပ်ပြီး truncated files ကို
လက်မခံပါ။ Network ပြန်ကောင်းတဲ့အခါ အပေါ်က `docker build` command ကို ပြန် run ပါ။
`--no-cache` မထည့်ပါနဲ့။

Model preparation နဲ့ tool downloads ကို Docker layers သီးခြားခွဲထားလို့ tool download
ပြတ်ရင် ပြီးထားတဲ့ models ကို ပြန်ယူစရာမလိုပါ။ အဟောင်း combined `RUN` အဆင့်မှာ ပျက်သွားတဲ့
model files တွေက completed layer အဖြစ် cache မဖြစ်ခဲ့လို့ ပထမ rebuild မှာ ပြန်ယူရနိုင်ပါတယ်။
Hugging Face ရဲ့ unauthenticated warning က ဒီ error ရဲ့အကြောင်းရင်း မဟုတ်ပါ။

Docker files/instructions ကို
[06_docker_and_appimage_rules.md](../rom_dynamics_rules/.rom_dynamics_rules/06_docker_and_appimage_rules.md)
အရ `.rom_docker/` ထဲမှာလည်း ထားပါတယ်။ App အသုံးပြုနည်းက
[07_how_to_use.md](../readme/07_how_to_use.md) မှာပါ။
