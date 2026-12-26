# Docker builder image တည်ဆောက်နည်း

Repository root မှာ အောက်က **docker build တစ်ကြိမ်** လုပ်ပါ။ Docker Engine running
ဖြစ်ရပြီး Linux x86_64 builder အတွက် internet နဲ့ disk space GB အများအပြား လိုပါတယ်။
Ubuntu 22.04 image နဲ့ Ubuntu 26.04 image နှစ်မျိုးလုံးအတွက် command တွေ အောက်မှာ ပါပါတယ်။

## PyTorch wheel cache (build မလုပ်ခင်)

Builder image နှစ်ခုအတွက် CUDA wheel files ကို repo ထဲမှာ သီးခြားသိမ်းထားပါတယ်—

- `.rom_docker/torch-wheels/ubuntu22/` — Ubuntu 22.04 builder အတွက်
- `.rom_docker/torch-wheels/ubuntu26/` — Ubuntu 26.04 builder အတွက်

ဒီ directory တွေမှာ `torch`/`torchaudio` wheels အပြင် ၎င်းတို့လိုတဲ့ `nvidia-*` CUDA runtime
dependencies နဲ့ Python dependency wheels အားလုံး ပါပြီး `.gitignore` မှာ ignore ထားလို့ git မတက်ပါ။
Dockerfile က အဲဒီ cache ကို build ချိန်မှာ `/tmp/torch-wheels` ထဲ copy ပြီး
`pip install --no-index --find-links` နဲ့ offline install လုပ်တာမို့ `docker build` တိုင်း torch
နဲ့ CUDA wheels တွေကို ပြန် download မလုပ်ပါ။

Cache မရှိတော့ရင် သို့မဟုတ် torch version update လုပ်ချိန်—

```bash
cd ~/Desktop/Git/rhythmokie
bash .rom_docker/prepare_torch_cache.sh ubuntu22 ubuntu26
```

Script က `/tmp/torch-wheels` ထဲမှာ ကျန်နေတဲ့ wheel/partial/index files ရှိရင် အရင်ကူးယူပြီး
ကျန်တာကို SHA-256 စစ်ကာ download လုပ်ပါတယ်။ ပြီးသွားရင် အောက်က `docker build`
command ကို run ပါ။ `--no-cache` မထည့်ပါနဲ့။

## Ubuntu 22.04 image

```bash
docker build --network host \
  --file .rom_docker/Dockerfile \
  --tag romrobotics/rhythmokie_builder:22.04 .
```

ဒီ command က container image ပဲ တည်ဆောက်ပါတယ်။ AppImage မထုတ်သေးပါ။ Image ပြီးသွားရင်
[02_how_to_build_appimage.md](02_how_to_build_appimage.md) အတိုင်း ကိုယ်တိုင် AppImage ထုတ်နိုင်ပါတယ်။

## Ubuntu 26.04 image

Ubuntu 26.04 base အတွက် [Dockerfile.ubuntu26](../.rom_docker/Dockerfile.ubuntu26) ကို သုံးပြီး tag ကို
`romrobotics/rhythmokie_builder:26.04` ပေးပါ။

```bash
docker build --network host \
  --file .rom_docker/Dockerfile.ubuntu26 \
  --tag romrobotics/rhythmokie_builder:26.04 .
```

Ubuntu 24.04 ကတည်းက t64 package အမည်တွေ သုံးတာကြောင့် `Dockerfile.ubuntu26` ထဲမှာ
`libasound2` အစား `libasound2t64` ထည့်ထားပါတယ်။ Python 3.11.18၊ module versions၊
AI weights နဲ့ AppImage tools တွေကတော့ Ubuntu 22.04 image နဲ့ အတူတူပါပဲ။

Ubuntu 26.04 image ထဲက versions ကြည့်ရန်—

```bash
docker run --rm romrobotics/rhythmokie_builder:26.04 \
  cat /opt/venv/installed-packages.txt
```

## Image ထဲမှာ ကြိုတင်ပြင်ဆင်ထားမယ့်အရာများ

| အရာ | ပါဝင်မည့်အရာ / နေရာ |
| --- | --- |
| Python | Ubuntu 22.04 သို့မဟုတ် Ubuntu 26.04 / Python 3.11၊ `/opt/venv` virtual environment |
| App modules | PySide6, numpy, soundfile, librosa, yt-dlp နဲ့ transitive dependencies |
| WiFi stream / QR | Python stdlib HTTP+SSE server နဲ့ PySide6 QR/widgets; default ON, port 8765, extra package မလို |
| AI modules (builder) | UVR6 headless inference၊ Torch/Torchaudio 2.9.1 CUDA 12.8၊ ONNX Runtime; base Linux AppImage ထဲမှာ Torch/CUDA/UVR6 modules မထည့်ပါ |
| GPU Support Pack inputs | Wheel cache `.rom_docker/torch-wheels/ubuntu22/` နဲ့ `ubuntu26/`, XLANCE MSR assets; pack ZIP build ကို [10_support_gpu_pack.md](10_support_gpu_pack.md) မှာ ကြည့်ပါ |
| Build tools | PyInstaller 6.18.0၊ pip/setuptools/wheel၊ compiler၊ patchelf/binutils |
| System resources | FFmpeg/ffprobe၊ Qt runtime libraries၊ Padauk မြန်မာ fonts |
| Spleeter CPU model | Spleeter 2stems ONNX (`vocals.onnx`, `accompaniment.onnx`, MIT, ~78.6 MB) — base AppImage နဲ့ Windows portable ထဲ ပါ |
| UVR instrument models | XLANCE MSR Vocals, Guitar, Keys, Synth, Bass, Drums, Percussion, Orchestra (MIT, ~1.64 GB) — builder cache/GPU Pack/Windows portable အတွက်; base Linux AppImage မပါ |
| Model licenses | Spleeter MIT license + UVR6 MIT source notice + XLANCE MSR MIT weights license |
| AppImage tools | `appimagetool-x86_64.AppImage` နဲ့ `runtime-x86_64` |

Python modules အားလုံးကို **image build လုပ်ချိန်မှာပဲ** install လုပ်ပြီး AI weights တွေကိုလည်း
အဲဒီအချိန်မှာ download လုပ်ပါတယ်။ AppImage ထုတ်ချိန်မှာ pip install၊ venv ဆောက်ခြင်းနဲ့
model/tool downloads တွေ ထပ်မလုပ်ပါ။ Image build အဆုံးမှာ runtime modules၊ Qt နဲ့ cached AI
models အားလုံးကို load စစ်ပါတယ်။ Default Spleeter 2stems က ONNX Runtime CPU ဖြင့် run
ပြီး GPU မလိုပါ။ Builder image ထဲမှာ CUDA 12.8 runtime libraries နဲ့ XLANCE MSR models
တွေ ရှိပေမဲ့ **base Linux AppImage က CPU-only** ဖြစ်အောင် PyInstaller မှာ Torch/Torchaudio/
`nvidia`/`triton` modules နဲ့ UVR weights တွေကို exclude လုပ်ပြီး bundle ကို
`prune_bundle.py` နဲ့ သေးအောင် လုပ်ပါတယ်။ XLANCE MSR mode ရွေးရင် Support tab က OS အလိုက်
GPU Support Pack (models 8 ခု + CUDA runtime wheels) ကို download/verify ပြီးမှ compatible
NVIDIA driver ရှိမှသာ GPU ကိုသုံးပါတယ်။ XLANCE MSR အတွက် CUDA မရှိရင် CPU fallback မရှိဘဲ
error ပြပါတယ်။ Windows portable build မှာတော့ XLANCE weights/CUDA runtime ကို bundle ထဲ
ထည့်ထားပါတယ်။ WiFi stream server နဲ့ QR က Python stdlib နဲ့ existing PySide6 ကိုပဲ သုံးလို့
Ubuntu 22.04 နဲ့ Ubuntu 26.04 image နှစ်ခုလုံးမှာ အပိုဆောင်း package ထည့်ရန် မလိုပါ။

Model catalogs က [models.json](../.rom_docker/models.json)၊
[Spleeter model catalog](../src/rhythmokie/resources/spleeter_models.json) နဲ့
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
`pyproject.toml`၊ build requirements၊ model catalog သို့မဟုတ် AI inference integration
ပြောင်းရင် image ပြန် build ပါ။ Build script က source inputs ကို image manifest နဲ့ နှိုင်းယှဉ်ပြီး
မကိုက်တဲ့ image ကို အသုံးမပြုဘဲ ရှင်းလင်းတဲ့ error နဲ့ ရပ်ပါမယ်။

Dockerfile/system packages ပြောင်းရင်လည်း အပေါ်က သက်ဆိုင်ရာ `docker build` command ကို ပြန်လုပ်ပါ။
Docker က မပြောင်းတဲ့ layers ကို cache ပြန်သုံးပါတယ်။ PyTorch CUDA 12.8 wheels ကို PyTorch index မှ
checksum စစ်ပြီးရယူရန် DoH သုံးထားတာကြောင့် container ထဲ `download.pytorch.org` DNS မရတဲ့
ပတ်ဝန်းကျင်တွင်လည်း install လုပ်နိုင်ပါတယ်။ PyPI/Google DoH ကွန်ရက်ကိုယ်တိုင် ပိတ်နေပါက
network/firewall ကို စစ်ပါ။

## AppImage tool download မှာ connection ပြတ်သွားရင်

`build_tools.py` မှာ `Connection reset by peer` ဖြစ်တာက AppImage tool/runtime download
connection ပြတ်သွားတာပါ။ Tool download ကို ၅ ကြိမ်အထိ retry လုပ်ပြီး truncated files ကို
လက်မခံပါ။ Network ပြန်ကောင်းတဲ့အခါ အပေါ်က `docker build` command ကို ပြန် run ပါ။
`--no-cache` မထည့်ပါနဲ့။

Model preparation နဲ့ tool downloads ကို Docker layers သီးခြားခွဲထားလို့ tool download
ပြတ်ရင် ပြီးထားတဲ့ models ကို ပြန်ယူစရာမလိုပါ။ အဟောင်း combined `RUN` အဆင့်မှာ ပျက်သွားတဲ့
model files တွေက completed layer အဖြစ် cache မဖြစ်ခဲ့လို့ ပထမ rebuild မှာ ပြန်ယူရနိုင်ပါတယ်။
Hugging Face ရဲ့ unauthenticated warning က ဒီ error ရဲ့အကြောင်းရင်း မဟုတ်ပါ။

## PyTorch wheel download timeout

`install_torch.py` က total timeout မထားဘဲ နှေးလွန်းတဲ့ connection ကို `--speed-time` နဲ့
ရပ်ပြီး `--continue-at -` နဲ့ partial file ကနေ ဆက်ယူပါတယ်။ Cache ထဲမှာ verified wheel ရှိရင်
PyTorch index/torch wheel ကို ပြန် download မလုပ်ပါ။

Docker files/instructions တွေကို `.rom_docker/` ထဲမှာလည်း ထားပါတယ်။ App အသုံးပြုနည်းက
[07_how_to_use.md](07_how_to_use.md) မှာပါ။ GPU Support Pack download/verify နဲ့ pack
ထုတ်နည်းကို [10_support_gpu_pack.md](10_support_gpu_pack.md) မှာ ကြည့်ပါ။
