# Docker builder image တည်ဆောက်နည်း

Repository root မှာ အောက်က **docker build တစ်ကြိမ်** လုပ်ပါ။ Docker Engine running
ဖြစ်ရပြီး Linux x86_64 builder အတွက် internet နဲ့ disk space GB အများအပြား လိုပါတယ်။

```bash
docker build --network host \
  --file .rom_docker/Dockerfile \
  --tag romrobotics/rhythmokie_builder:22.04 .
```

ဒီ command က container image ပဲ တည်ဆောက်ပါတယ်။ AppImage မထုတ်သေးပါ။ Image ပြီးသွားရင်
[02_how_to_build_appimage.md](02_how_to_build_appimage.md) အတိုင်း ကိုယ်တိုင် AppImage ထုတ်နိုင်ပါတယ်။

## Image ထဲမှာ ကြိုတင်ပြင်ဆင်ထားမယ့်အရာများ

| အရာ | ပါဝင်မည့်အရာ / နေရာ |
| --- | --- |
| Python | Ubuntu 22.04 / Python 3.11၊ `/opt/venv` virtual environment |
| App modules | PySide6, numpy, soundfile, librosa, yt-dlp နဲ့ transitive dependencies |
| AI modules | UVR6 headless inference၊ Torch/Torchaudio 2.9.1 CUDA 12.8၊ ONNX Runtime |
| Build tools | PyInstaller 6.18.0၊ pip/setuptools/wheel၊ compiler၊ patchelf/binutils |
| System resources | FFmpeg/ffprobe၊ Qt runtime libraries၊ Padauk မြန်မာ fonts |
| UVR instrument models | XLANCE MSR Vocals, Guitar, Keys, Synth, Bass, Drums, Percussion, Orchestra (MIT, ~1.6 GB) |
| Model licenses | UVR6 MIT source notice + XLANCE MSR MIT weights license |
| AppImage tools | `appimagetool-x86_64.AppImage` နဲ့ `runtime-x86_64` |

Python modules အားလုံးကို **image build လုပ်ချိန်မှာပဲ** install လုပ်ပြီး AI weights တွေကိုလည်း
အဲဒီအချိန်မှာ download လုပ်ပါတယ်။ AppImage ထုတ်ချိန်မှာ pip install၊ venv ဆောက်ခြင်းနဲ့
model/tool downloads တွေ ထပ်မလုပ်ပါ။ Image build အဆုံးမှာ runtime modules၊ Qt နဲ့ cached AI
models အားလုံးကို load စစ်ပါတယ်။ CUDA 12.8 runtime libraries ပါဝင်ပြီး compatible NVIDIA
driver တွေ့လျှင် GPU ကိုသုံးပါတယ်။ GPU မရှိသည့်စက်တွင်လည်း CPU mode အဖြစ် အလုပ်လုပ်ပါတယ်။
Builder က Python 3.11.18 source release ကို SHA-256 pin လုပ်ပြီး build လုပ်ပါတယ်၊ Launchpad
PPA ကို မှီခိုစရာမလိုပါ။

Model catalogs က [.rom_docker/models.json](../.rom_docker/models.json) နဲ့
[UVR model catalog](../src/rhythmokie/resources/uvr_models.json) မှာပါ။ Image ထဲမှာ—

- `/opt/venv/installed-packages.txt` — install ဖြစ်ခဲ့သော module versions အတိအကျ။
- `/opt/rhythmokie-assets/models/` — AI model weights အားလုံး။
- `/opt/rhythmokie-assets/tools/` — AppImage tool/runtime။
- `/opt/rhythmokie-assets/builder.json` — source dependency/model inputs နဲ့ tool checksums။

Versions ကြည့်ရန်—

```bash
docker run --rm romrobotics/rhythmokie_builder:22.04 \
  cat /opt/venv/installed-packages.txt
```

## Source နဲ့ user data

Image ထဲကို application source snapshot နဲ့ build helpers ပဲ copy လုပ်ပါတယ်။ **User ရဲ့
lyrics၊ chords၊ song library၊ downloaded song files နဲ့ database ကို image ထဲ မထည့်ပါ။**
အဲဒီ data တွေက user computer ပေါ်မှာပဲ ရှိပါတယ်။ AI model weights ကတော့ image ထဲမှာ ပါပါတယ်။

AppImage build မှာ repository source ကို `/workspace` မှာ mount လုပ်ပြီး လက်ရှိ code ကို
အသစ် package လုပ်ပါတယ်။ UI/source code ပဲပြောင်းရင် image ပြန် build မလိုပါ။
`pyproject.toml`၊ build requirements၊ model catalog သို့မဟုတ် UVR integration ပြောင်းရင်
image ပြန် build ပါ။ Build script က source inputs ကို image manifest နဲ့ နှိုင်းယှဉ်ပြီး
မကိုက်တဲ့ image ကို အသုံးမပြုဘဲ ရှင်းလင်းတဲ့ error နဲ့ ရပ်ပါမယ်။

Dockerfile/system packages ပြောင်းရင်လည်း အပေါ်က `docker build` command ကို ပြန်လုပ်ပါ။
Docker က မပြောင်းတဲ့ layers ကို cache ပြန်သုံးပါတယ်။ PyTorch CUDA 12.8 wheels ကို PyTorch index မှ
checksum စစ်ပြီးရယူရန် DoH သုံးထားတာကြောင့် container ထဲ `download.pytorch.org` DNS မရတဲ့
ပတ်ဝန်းကျင်တွင်လည်း install လုပ်နိုင်ပါတယ်။ PyPI/Google DoH ကွန်ရက်ကိုယ်တိုင် ပိတ်နေပါက
network/firewall ကို စစ်ပါ။

## AppImage tool download မှာ connection ပြတ်သွားရင်

`build_tools.py` မှာ `Connection reset by peer` ဖြစ်တာက AppImage tool/runtime download
connection ပြတ်သွားတာပါ။ UVR model preparation logs ပြီးပြီးသားဆိုရင် model error
မဟုတ်ပါ။ Tool download ကို ၅ ကြိမ်အထိ အလိုအလျောက် retry လုပ်ပြီး truncated file ကိုလည်း
လက်မခံပါ။ Retry မအောင်မြင်သေးရင် network ပြန်ကောင်းတဲ့အချိန် အပေါ်က `docker build`
command ကိုပဲ ပြန် run ပါ။ `--no-cache` မထည့်ပါနဲ့။

Python modules၊ AI models၊ AppImage tool နဲ့ runtime downloads ကို Docker layers သီးခြား
ခွဲထားလို့ tool download ပြတ်ရင် ပြီးထားတဲ့ model layer ကို cache ပြန်သုံးပါတယ်။
အဟောင်း Dockerfile ရဲ့ combined `RUN` အဆင့်မှာ ပျက်သွားတဲ့ files တွေက completed layer
အဖြစ် cache မဖြစ်ခဲ့လို့ ဒီပြင်ဆင်မှုနဲ့ ပထမတစ်ကြိမ် rebuild မှာ models ကို ပြန်ယူရနိုင်ပါတယ်။

Hugging Face ရဲ့ unauthenticated / `HF_TOKEN` warning က ဒီ connection error ရဲ့အကြောင်းရင်း
မဟုတ်ပါ။ Public model weights ကို token မထည့်ဘဲ download လုပ်နိုင်ပါတယ်။
UVR weights တွေကို BuildKit cache ထဲမှာ checksum စစ်ပြီး အရင်ထိန်းထားတာကြောင့် build ကို
ပြန်စရရင် ပြီးပြီးသား model files တွေကို ပြန် download မလုပ်တော့ပါ။

Docker files/instructions ကို
[06_docker_and_appimage_rules.md](../rom_dynamics_rules/.rom_dynamics_rules/06_docker_and_appimage_rules.md)
အရ `.rom_docker/` ထဲမှာလည်း ထားပါတယ်။ App အသုံးပြုနည်းက
[07_how_to_use.md](07_how_to_use.md) မှာပါ။
