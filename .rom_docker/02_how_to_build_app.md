# docker run နဲ့ AppImage ထုတ်နည်း

အရင် [01_how_to_build_docker_image.md](01_how_to_build_docker_image.md) အတိုင်း full builder
image ကို တည်ဆောက်ထားပါ။ Python modules၊ virtual environment၊ AI weights နဲ့ build tools
အားလုံး image ထဲမှာ အဆင်သင့်ရှိပါတယ်။ AppImage မထုတ်ခင် dependencies download/install
လုပ်ဖို့ သီးခြားအဆင့် မလိုပါ။ Ubuntu 22.04 နဲ့ Ubuntu 26.04 image နှစ်မျိုးလုံးအတွက်
`docker run` command တွေ အောက်မှာ ပါပါတယ်။

## Ubuntu 22.04 image

Repository root မှာ run ပါ—

```bash
mkdir -p build .rom_docker/dl
docker run --rm --network none \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source="$(pwd)",target=/workspace,readonly \
  --mount type=bind,source="$(pwd)/build",target=/build \
  --mount type=bind,source="$(pwd)/.rom_docker/dl",target=/downloads \
  romrobotics/rhythmokie_builder:22.04 \
  bash /workspace/.rom_docker/build_app.sh appimage
```

## Ubuntu 26.04 image

Ubuntu 26.04 builder image (`romrobotics/rhythmokie_builder:26.04`) ကို သုံးလိုရင် image
tag ကို ပြောင်းပြီး အောက်အတိုင်း run ပါ။

```bash
mkdir -p build .rom_docker/dl
docker run --rm --network none \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source="$(pwd)",target=/workspace,readonly \
  --mount type=bind,source="$(pwd)/build",target=/build \
  --mount type=bind,source="$(pwd)/.rom_docker/dl",target=/downloads \
  romrobotics/rhythmokie_builder:26.04 \
  bash /workspace/.rom_docker/build_app.sh appimage
```

Output နဲ့ cache သုံးပုံကတော့ Ubuntu 22.04 build အတိုင်းပဲ ဖြစ်ပါတယ်။ AppImage file အမည်မှာ
build target OS အမည်နဲ့ version (git tag) ပါပါတယ် — ဥပမာ tag `v0.0.0` ဖြစ်ရင် Ubuntu 22.04 က
`Rhythmokie-Ubuntu-22.04-v0.0.0-x86_64.AppImage`၊ Ubuntu 26.04 က
`Rhythmokie-Ubuntu-26.04-v0.0.0-x86_64.AppImage` ဖြစ်ပါတယ်။ HEAD မှာ tag မရှိရင်
`git describe --tags --abbrev=0` က ပြန်ပေးတဲ့ အနီးစပ်ဆုံး tag ကို version အဖြစ် သုံးပါတယ်။ `portable` mode လိုရင်
နောက်ဆုံး argument ကို `portable` ပြောင်းပါ။ AppImage/portable app ထဲမှာ WiFi Stream tab
(default port 8765၊ QR နဲ့ HTTP+SSE Android streaming) နဲ့ About tab ပါပြီး stream/QR အတွက်
build script က module တွေကို အလိုအလျောက် ထည့်ပေးပါတယ်။

Source ကို read-only mount လုပ်ထားပြီး AppImage/binary output က host ရဲ့ `build/` ထဲမှာ
ထွက်ပါတယ်။ `.rom_docker/dl/` ကို artifacts cache အဖြစ် mount ပြန်သုံးပါတယ်။ Host UID/GID
နဲ့ run လို့ outputs တွေကို host user ပိုင်ပါတယ်။ privileged container/FUSE device မလိုပါ။

Build က `--network none` နဲ့ run ပြီး image ထဲက `/opt/venv` ကို တိုက်ရိုက်သုံးပါတယ်။
**pip install၊ Python modules download နဲ့ venv အသစ်ဆောက်ခြင်း မလုပ်ပါ။** AppImage tool/runtime
ကို image ထဲကနေ `.rom_docker/dl/` ထဲ အလိုအလျောက် copy ထည့်ပြီး နောက် build တွေမှာ cache
ပြန်သုံးပါတယ်။ File size/SHA-256 စစ်ပြီး မရှိ၊ ပျက် သို့မဟုတ် image version နဲ့ မကိုက်တဲ့ tool
ကို image copy နဲ့ အစားထိုးပါတယ်။ ဒီအဆင့်မှာ internet မလိုပါ။

## Mount mapping

| Host path | Container path / အသုံးပြုပုံ |
| --- | --- |
| Repository root | `/workspace` — လက်ရှိ app source၊ read-only |
| `build/` | `/build` — binary/AppImage output |
| `.rom_docker/dl/` | `/downloads` — persistent AppImage tools/cache |
| `.rom_docker/dl/appimagetool-x86_64.AppImage` | Image ကနေ seed လုပ်ပြီး ပြန်သုံးတဲ့ tool |
| `.rom_docker/dl/runtime-x86_64` | Cached AppImage runtime |
| `.rom_docker/dl/appimage-tools.json` | Cached tool sizes နဲ့ SHA-256 checksums |

အရင် cache ထဲက wheels/download files တွေကို ဖျက်စရာမလိုပါ။ AppImage build ကတော့
preinstalled image modules ကို သုံးလို့ wheels ကို install ပြန်မလုပ်ပါ။

## ရလဒ်

- `build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage` (Ubuntu 22.04 build) သို့မဟုတ်
  `build/Rhythmokie-Ubuntu-26.04-<tag>-x86_64.AppImage` (Ubuntu 26.04 build)
  — `<tag>` က လက်ရှိ git tag သို့မဟုတ် အနီးစပ်ဆုံး tag (ဥပမာ `v0.0.0`)
- `build/portable/rhythmokie/` — executable နဲ့ `_internal` ပါတဲ့ portable folder။
- `build/portable/rhythmokie/build-info.json` — build target OS၊ version နဲ့ architecture။
- `build/Rhythmokie.AppDir/`
- `build/installed-packages.txt` — builder image module versions။

Portable folder ပဲ လိုရင် အပေါ်က `docker run` command ရဲ့ နောက်ဆုံး argument `appimage` ကို
`portable` ပြောင်းပါ။ `build/portable/rhythmokie/` folder တစ်ခုလုံးကို အတူသုံးရပါတယ်။

## ဖွင့်ခြင်း

```bash
chmod +x build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage
./build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage
```

FUSE မရှိတဲ့စက်မှာ—

```bash
APPIMAGE_EXTRACT_AND_RUN=1 ./build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage
```

User ရဲ့ lyrics/chords၊ song library နဲ့ downloaded songs တွေကို **image/AppImage ထဲ
မထည့်ပါ**။ အဲဒီ data တွေက user computer ပေါ်မှာပဲ သိမ်းပါတယ်။ Base AppImage မှာ Spleeter
2stems CPU weights (~78.6 MB) နဲ့ CPU-only audio modules ပဲပါပြီး XLANCE MSR models 8 ခုနဲ့
NVIDIA CUDA runtime wheels တွေကို မထည့်တော့ပါ။ Build က Torch/Torchaudio/`nvidia`/`triton`
modules တွေကို PyInstaller မှာ exclude လုပ်ပြီး `prune_bundle.py` နဲ့ header files၊ test
folders၊ `triton`၊ `nvidia-cusolver` နဲ့ မလိုတဲ့ PySide6 modules တွေကို ဖျက်ပေးပါတယ်။
App ထဲက **Support → Download GPU Support Pack** ကနေ OS အလိုက် ZIP ကို
download/checksum verify လုပ်ပြီးမှ GPU models နှစ်ခုကို ရွေးနိုင်ပါတယ်။ NVIDIA GPU/driver
မရှိရင် GPU mode ကို မဖွင့်ပါဘူး။ Windows portable build မှာတော့ XLANCE weights/CUDA
runtime ကို bundle ထဲ ထည့်ထားပါတယ်။

## App icon

AppImage ရဲ့ app icon ကို `.rom_docker/rhythmokie.svg` (canonical source) နဲ့
`.rom_docker/rhythmokie.png` ကနေ install လုပ်ပါတယ်။ `build_app.sh` က PNG ကို
AppDir root နဲ့ `usr/share/icons/hicolor/256x256/apps/rhythmokie.png` ထဲ ထည့်ပြီး
SVG ကို scalable icon အဖြစ် install ပါတယ်။ Icon ပြင်ရင် `python3 scripts/sync_icons.py`
run ပြီး AppImage ကို ပြန် build ပါ။

## GPU Support Pack ZIP ဖန်တီးခြင်း

Base AppImage မှာ Spleeter CPU အပြင် GPU stack မပါတော့ဘဲ XLANCE MSR GPU feature ကို
Support tab က **Download GPU Support Pack** နဲ့ ထည့်ပေးပါတယ်။ OS အလိုက် ZIP တွေကို
အောက်က command နဲ့ ဖန်တီးပါ—

```bash
cd ~/Desktop/Git/rhythmokie
bash .rom_docker/prepare_torch_cache.sh ubuntu22 ubuntu26
python3 .rom_docker/prepare_uvr_assets.py \
  --source . --destination .rom_docker/dl/gpu-support/assets/uvr
python3 .rom_docker/build_gpu_support_packs.py \
  --platforms ubuntu22 ubuntu26 windows11
```

လိုအပ်တဲ့ input တွေ—

- `.rom_docker/torch-wheels/ubuntu22/` နဲ့ `.rom_docker/torch-wheels/ubuntu26/` — verified
  CUDA wheels (torch/torchaudio + `nvidia-*` + dependencies); cache ရှိပြီးသားဆိုရင်
  `prepare_torch_cache.sh` က ပြန် download မလုပ်ပါ။
- `.rom_docker/dl/gpu-support/assets/uvr/` — XLANCE MSR `.ckpt` 8 ခုနဲ့ licenses/catalog။
- Python 3.11+ (pack builder က stdlib `zipfile`/`hashlib` သာ သုံးပါတယ်)။

Output က `.rom_docker/dl/gpu-support/` ထဲမှာ—

- `Rhythmokie-GPU-Support-Ubuntu22.04.zip` နဲ့ `.zip.sha256`
- `Rhythmokie-GPU-Support-Ubuntu26.04.zip` နဲ့ `.zip.sha256`
- `Rhythmokie-GPU-Support-Windows11.zip` နဲ့ `.zip.sha256` (instructions only)
- Ubuntu pack တစ်ခုလျှင် ~4.77 GB ဖြစ်ပြီး Windows pack က ~1 KB ပါ။

Script က `src/rhythmokie/resources/gpu_support.json` ထဲမှာ `filename`, `label`, `size`,
`sha256`, `instruction_only` တွေကို အလိုလျောက် update လုပ်ပြီး ရှိပြီးသား `url` ကို
ထိန်းထားပါတယ်။ ZIP တွေကို Google Drive စသည်တို့မှာ တင်ပြီး `gpu_support.json` ထဲက
OS အလိုက် `url` တန်ဖိုးများကို ထည့်ပါ။ Google Drive file share link
(`/file/d/<id>/view?usp=sharing`) ကို app က runtime မှာ direct download URL အဖြစ်
ပြောင်းပေးပါတယ်။ Config ပြင်ပြီးရင် AppImage/Windows ZIP ကို ပြန် build ရပါမယ်။
Rebuild မလုပ်ဘဲ URL/SHA-256/size ကို စမ်းချင်ရင် `RHYTHMOKIE_GPU_SUPPORT_URL*`၊
`RHYTHMOKIE_GPU_SUPPORT_SHA256*`၊ `RHYTHMOKIE_GPU_SUPPORT_SIZE*` environment variables
တွေကို သုံးနိုင်ပါတယ်။

ZIP ထဲမှာ `manifest.json` နဲ့ file တစ်ခုချင်း SHA-256 ပါပြီး app က download လုပ်ချိန်
ZIP checksum နဲ့ file checksum အားလုံးကို စစ်ဆေးမှာ ဖြစ်ပါတယ်။ Pack install လုပ်တဲ့
user data path၊ env override၊ checksum flow နဲ့ ပြဿနာဖြေရှင်းခြင်းကို
[10_support_gpu_pack.md](../readme/10_support_gpu_pack.md) မှာ အသေးစိတ်ကြည့်ပါ။
`.rom_docker/dl/` က `.gitignore` မှာ ignore ထားလို့ 4.77 GB ZIP တွေ git မတက်ပါ။

Build script က source dependency/model inputs နဲ့ image manifest မကိုက်ရင် image ပြန် build
လုပ်ဖို့ ပြောပြီး packaging မစခင် ရပ်ပါမယ်။ UI/source သီးသန့်ပြောင်းတာကတော့ source mount
ကနေ ချက်ချင်းသုံးလို့ image rebuild မလိုပါ။ App အသုံးပြုနည်းက
[07_how_to_use.md](../readme/07_how_to_use.md) မှာပါ။ Windows အတွက်
[03_how_to_build_window_app.md](03_how_to_build_window_app.md) နဲ့ iOS/iPad အတွက်
[04_how_to_build_ios_ipad_app.md](04_how_to_build_ios_ipad_app.md) ကို ကြည့်ပါ။
