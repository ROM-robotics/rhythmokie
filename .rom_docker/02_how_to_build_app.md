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
build target OS အမည်ပါပါတယ် — Ubuntu 22.04 က `Rhythmokie-Ubuntu-22.04-x86_64.AppImage`၊ Ubuntu 26.04 က
`Rhythmokie-Ubuntu-26.04-x86_64.AppImage` ဖြစ်ပါတယ်။ `portable` mode လိုရင်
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

- `build/Rhythmokie-Ubuntu-22.04-x86_64.AppImage` (Ubuntu 22.04 build) သို့မဟုတ်
  `build/Rhythmokie-Ubuntu-26.04-x86_64.AppImage` (Ubuntu 26.04 build)
- `build/portable/rhythmokie/` — executable နဲ့ `_internal` ပါတဲ့ portable folder။
- `build/portable/rhythmokie/build-info.json` — build target OS၊ version နဲ့ architecture။
- `build/Rhythmokie.AppDir/`
- `build/installed-packages.txt` — builder image module versions။

Portable folder ပဲ လိုရင် အပေါ်က `docker run` command ရဲ့ နောက်ဆုံး argument `appimage` ကို
`portable` ပြောင်းပါ။ `build/portable/rhythmokie/` folder တစ်ခုလုံးကို အတူသုံးရပါတယ်။

## ဖွင့်ခြင်း

```bash
chmod +x build/Rhythmokie-Ubuntu-22.04-x86_64.AppImage
./build/Rhythmokie-Ubuntu-22.04-x86_64.AppImage
```

FUSE မရှိတဲ့စက်မှာ—

```bash
APPIMAGE_EXTRACT_AND_RUN=1 ./build/Rhythmokie-Ubuntu-22.04-x86_64.AppImage
```

User ရဲ့ lyrics/chords၊ song library နဲ့ downloaded songs တွေကို **image/AppImage ထဲ
မထည့်ပါ**။ အဲဒီ data တွေက user computer ပေါ်မှာပဲ သိမ်းပါတယ်။ UVR6 XLANCE MSR model weights
နဲ့ လိုင်စင် notices တွေကတော့ builder image မှတစ်ဆင့် AppImage ထဲပါဝင်ပါတယ်။ Spleeter
2stems CPU weights (~78.6 MB) နဲ့ UVR6 XLANCE MSR GPU weights (~1.64 GB) နှစ်မျိုးလုံးပါဝင်ပြီး
packaged app မှာ model weights ကို ပထမ run အချိန် ထပ် download လုပ်စရာမလိုပါ။

Build script က source dependency/model inputs နဲ့ image manifest မကိုက်ရင် image ပြန် build
လုပ်ဖို့ ပြောပြီး packaging မစခင် ရပ်ပါမယ်။ UI/source သီးသန့်ပြောင်းတာကတော့ source mount
ကနေ ချက်ချင်းသုံးလို့ image rebuild မလိုပါ။ App အသုံးပြုနည်းက
[07_how_to_use.md](../readme/07_how_to_use.md) မှာပါ။ Windows အတွက်
[03_how_to_build_window_app.md](03_how_to_build_window_app.md) နဲ့ iOS/iPad အတွက်
[04_how_to_build_ios_ipad_app.md](04_how_to_build_ios_ipad_app.md) ကို ကြည့်ပါ။
