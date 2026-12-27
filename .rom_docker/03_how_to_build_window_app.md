# Windows app တည်ဆောက်နည်း

Windows x86_64 portable app ကို native Windows စက်ပေါ်မှာ PyInstaller နဲ့ build လုပ်ပါတယ်။
Linux Docker/AppImage build ကို Windows အတွက် မသုံးပါ။

## Windows စက်ပေါ်မှာ build ခြင်း

Python 3.11 x64 install ပြီး repository root ရဲ့ PowerShell မှာ—

```powershell
cd ~/Desktop/Git/rhythmokie
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade -r .rom_docker/requirements-build.txt
.venv\Scripts\python.exe -m pip install torch==2.9.1 torchaudio==2.9.1 --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python.exe -m pip install -e '.[separation,dev]'
.venv\Scripts\python.exe scripts/build_windows.py
```

Build မလုပ်ခင် lint/tests ကို စစ်နိုင်ပါတယ်—

```powershell
cd ~/Desktop/Git/rhythmokie
.venv\Scripts\python.exe -m ruff check src tests scripts .rom_docker
.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_build_artifacts.py
```

Linux Docker artifact/bash tests ကို Windows မှာ မပြေးပါ။ Default Spleeter 2stems က CPU ပေါ်မှာ
run ပြီး XLANCE MSR multi-track/vocals-only mode တွေက NVIDIA CUDA GPU ကို မဖြစ်မနေလိုပါတယ်။
CUDA မရှိရင် CPU fallback မရှိဘဲ error ပြပါမယ်။ Full-song separation နဲ့ desktop audio playback ကို
Windows စက်ပေါ်မှာ ထပ်စမ်းသင့်ပါတယ်။

Output က `build/Rhythmokie-Windows-<tag>-x86_64.zip` နဲ့ `.zip.sha256` ပါ။ `<tag>` က
လက်ရှိ git tag သို့မဟုတ် အနီးစပ်ဆုံး tag ဖြစ်ပါတယ် (ဥပမာ `v0.0.0` →
`Rhythmokie-Windows-v0.0.0-x86_64.zip`)။ ZIP ထဲက portable executable က
`Rhythmokie/Rhythmokie-<tag>.exe` ဖြစ်ပါတယ်။ Portable folder က
`build/windows/Rhythmokie/` ပါ။ Build resources က `.rom_docker/dl/windows/` ထဲ
သိမ်းထားပါတယ်။ Package versions ကို portable folder ရဲ့ `installed-packages.txt` မှာ
ကြည့်နိုင်ပါတယ်။

## GitHub Actions (Windows only)

[`.github/workflows/windows.yml`](../.github/workflows/windows.yml) က `windows-latest`
runner ပေါ်မှာ Windows x86_64 portable build ကိုပဲ run ပါတယ်။ Push/PR တိုင်း၊ tag
push တိုင်း (သို့မဟုတ် Actions tab ကနေ `Windows` → **Run workflow**) tests တွေ run ပြီး
`Rhythmokie-Windows-<tag>-x86_64.zip` နဲ့ checksum ကို artifact အဖြစ် 14 ရက်ကြာ upload
ပါတယ်။ `.rom_docker/dl/windows` resources ကို Actions cache နဲ့ ပြန်သုံးပါတယ်။
Workflow မှာ Linux/macOS job မရှိပါ။

ZIP ကို folder တစ်ခုထဲ အပြည့်ဖြည်ပြီး `Rhythmokie/Rhythmokie-<tag>.exe` ကို ဖွင့်ပါ။
`_internal` folder ကို executable ဘေးမှာထားပါ။

ZIP ထဲမှာ FFmpeg/ffprobe 7.1.1၊ Padauk fonts၊ Spleeter 2stems CPU models (~78.6 MB)၊
UVR6 XLANCE MSR GPU models (~1.64 GB)၊ CUDA 12.8 PyTorch/Torchaudio runtime နဲ့
licenses တွေ ပါပါတယ်။ Build script က WiFi Stream/QR၊ Support tab နဲ့ `gpu_support.json`
တွေကိုလည်း PyInstaller bundle ထဲ ထည့်ထားပြီး stream က default ON / port 8765 ပါ။
PyInstaller bundle ပြီးရင် `prune_bundle.py` က header files၊ test folders၊ `triton`၊
`nvidia-cusolver` နဲ့ မလိုတဲ့ PySide6 modules တွေကို ဖျက်ပြီး portable ZIP ကို
ပိုသေးအောင် လုပ်ပါတယ်။ Download URL/revision နဲ့
SHA-256 hash တွေကို `prepare_spleeter_assets.py`၊ `prepare_uvr_assets.py`၊ model catalogs နဲ့
[build_windows.py](../scripts/build_windows.py) မှာ pin ထားပါတယ်။
ပြည့်စုံတဲ့ verified resource files ရှိရင် ပြန် download မလုပ်ပါ။

Windows portable ZIP မှာ XLANCE weights နဲ့ CUDA runtime ပါပြီးသားဖြစ်လို့ Support tab ရဲ့
**Windows 11 GPU Support Pack** က NVIDIA driver လမ်းညွှန် (instructions only၊ ~1 KB)
သာ ပါပြီး CUDA wheels/models ထပ်မပို့ပါဘူး။ Support tab ရဲ့ runtime status က
`nvidia-smi -L` နဲ့ NVIDIA driver ကို စစ်ပြီး pack install ပြီး + driver အဆင်ပြေမှ
`GPU ready` ဖြစ်ပါတယ်။ NVIDIA GPU/driver မရှိရင် `GPU not ready` ပြပြီး XLANCE MSR
options တွေ disable ဖြစ်နေပါမယ်။ Support tab အသေးစိတ်ကို
[10_support_gpu_pack.md](../readme/10_support_gpu_pack.md) မှာ ကြည့်ပါ။

Song files၊ lyrics/chords နဲ့ library database ကို ZIP ထဲ မထည့်ပါ။
Library နဲ့ user-imported lyrics/chords က user ရဲ့ computer ပေါ်မှာပဲ ရှိပါတယ်။ AI weights
တွေက Windows portable app ထဲ bundled ပါပါတယ်။ Build အချိန်မှာ models ကို
`.rom_docker/dl/windows/resources/models/spleeter/` နဲ့
`.rom_docker/dl/windows/resources/models/uvr/` ထဲ verify လုပ်ပြီးမှ package လုပ်ပါတယ်။

GUI executable က console subsystem နဲ့ build ပြီး console ကို အစပိုင်းမှာ hide လုပ်ပါတယ်။
ဒါကြောင့် frozen background worker ရဲ့ JSON stdout protocol ဆက်အလုပ်လုပ်ပါတယ်။
Windows executable က unsigned portable build ဖြစ်ပြီး installer/MSIX မဟုတ်ပါ။

## App icon

Windows executable icon က `.rom_docker/rhythmokie.ico` (16/24/32/48/64/128/256 px) ကို
PyInstaller `--icon` နဲ့ ထည့်ထားပြီး runtime window icon
`src/rhythmokie/resources/rhythmokie.png` ကိုလည်း bundle ထဲ ထည့်ပါတယ်။ နှစ်ခုလုံးကို
canonical `.rom_docker/rhythmokie.svg` ကနေ `python3 scripts/sync_icons.py` နဲ့
generate ပါတယ်။ Icon ပြင်ရင် sync လုပ်ပြီး Windows build ကို ပြန် run ပါ။

Linux အတွက် [02_how_to_build_app.md](02_how_to_build_app.md) နဲ့ iOS/iPad အတွက်
[04_how_to_build_ios_ipad_app.md](04_how_to_build_ios_ipad_app.md) ကို ကြည့်ပါ။

References:
- [CUDA 12.8 PyTorch wheels](https://download.pytorch.org/whl/cu128/)
- [FFmpeg distribution hash](https://github.com/microsoft/winget-pkgs/blob/master/manifests/g/Gyan/FFmpeg/7.1.1/Gyan.FFmpeg.installer.yaml)
- [Padauk source](https://github.com/silnrsi/font-padauk/tree/306e1a9b83343829f62f6720103c9d86d86a262d)
