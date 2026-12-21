# Rhythmokie Docker image နဲ့ AppImage build လုပ်နည်း

ဒီ build workflow က
[`06_docker_and_appimage_rules.md`](../rom_dynamics_rules/.rom_dynamics_rules/06_docker_and_appimage_rules.md)
အတိုင်း `.rom_docker/` ထဲမှာ Dockerfile နဲ့ build instructions ကို ထားပါတယ်။
Commands တွေကို repository root မှာ run ပါ။ Target က Linux x86_64 CPU app ပါ။

## 1. Docker builder image

Docker Engine running ဖြစ်ပြီး `docker version` မှာ server information တွေ ပေါ်ရပါမယ်။

```bash
mkdir -p build .rom_docker/dl
docker build --platform linux/amd64 \
  --file .rom_docker/Dockerfile \
  --tag rhythmokie-builder:22.04 .
```

Ubuntu 22.04 base image ထဲမှာ Python၊ FFmpeg၊ Qt runtime libraries နဲ့ Padauk fonts ကို
ပြင်ဆင်ပါတယ်။ အသေးစိတ်က
[.rom_docker/01_how_to_build_docker_image.md](../.rom_docker/01_how_to_build_docker_image.md) မှာပါ။

## 2. AppImage ထုတ်ခြင်း

```bash
mkdir -p build .rom_docker/dl
docker run --rm --platform linux/amd64 \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source="$(pwd)",target=/workspace,readonly \
  --mount type=bind,source="$(pwd)/build",target=/build \
  --mount type=bind,source="$(pwd)/.rom_docker/dl",target=/downloads \
  rhythmokie-builder:22.04 \
  bash /workspace/.rom_docker/build_app.sh appimage
```

`build/` က binary/AppImage output အတွက် writable mount ဖြစ်ပြီး `.rom_docker/dl/` က
download/cache အတွက် writable mount ပါ။ Container ဖျက်ပြီးနောက် output နဲ့ downloads တွေ
host မှာ ကျန်ပါတယ်။ AppImage packaging အတွက် privileged container မလိုပါ။

ပြီးရင် အောက်ပါဖိုင်တွေ ရပါမယ်။

- `build/Rhythmokie-x86_64.AppImage`
- `build/portable/rhythmokie/` — portable app folder တစ်ခုလုံး
- `build/installed-packages.txt` — install ဖြစ်ခဲ့တဲ့ dependency versions

Portable binary folder ပဲ လိုရင် နောက်ဆုံး command ရဲ့ `appimage` ကို `portable` ပြောင်းပါ။
အသေးစိတ်နဲ့ cache/output mapping ကို
[.rom_docker/02_how_to_build_app.md](../.rom_docker/02_how_to_build_app.md) မှာ ကြည့်ပါ။

## 3. Run ခြင်း

```bash
chmod +x build/Rhythmokie-x86_64.AppImage
./build/Rhythmokie-x86_64.AppImage
```

အသုံးပြုနည်း၊ FUSE မရှိတဲ့စက်မှာ run နည်းနဲ့ local Python setup ကို
[02_how_to_use.md](02_how_to_use.md) မှာ ထည့်ထားပါတယ်။
