# Windows portable build

Windows x86_64 version ကို native `windows-2022` GitHub runner ပေါ်မှာ PyInstaller နဲ့
build လုပ်ပါတယ်။ Linux Docker/AppImage build ကို မသုံးပါ။

## GitHub Actions

Workflow က [windows-build.yml](../.github/workflows/windows-build.yml) မှာပါ။
ဒီဖိုင်နဲ့ source ပြောင်းလဲမှုတွေ repository ပေါ် push လုပ်ပြီးနောက်—

1. GitHub repository ရဲ့ **Actions → Windows portable build** ကို ဖွင့်ပါ။
2. **Run workflow** နဲ့ branch ရွေးပြီး စတင်နိုင်ပါတယ်။ `main`/`master` push၊ `v*` tag နဲ့
   သက်ဆိုင်တဲ့ pull requests တွေမှာလည်း အလိုအလျောက် run ပါတယ်။
3. အောင်မြင်တဲ့ run ရဲ့ **Artifacts → Rhythmokie-Windows-x86_64** ကို download လုပ်ပါ။
4. Artifact ထဲက `Rhythmokie-Windows-x86_64.zip` ကို folder တစ်ခုထဲ အပြည့်ဖြည်ပြီး
   `Rhythmokie/Rhythmokie.exe` ကို ဖွင့်ပါ။ `_internal` folder ကို executable ဘေးမှာထားပါ။

Workflow က Python 3.11 x64၊ CUDA 12.8 Torch/Torchaudio 2.9.1၊ app modules နဲ့ build tools ကို
install လုပ်ပြီး lint/tests၊ frozen `--version`/worker `--help`၊ FFmpeg/ffprobe version
စစ်ဆေးမှုတွေ လုပ်ပါတယ်။ Linux Docker artifact/bash tests ကို Windows မှာ မပြေးပါ။
Auto mode က NVIDIA GPU ရှိရင်သုံးပြီး မရှိရင် CPU fallback လုပ်ပါတယ်။ Full-song separation
နဲ့ desktop audio playback ကို Windows စက်ပေါ်မှာ ထပ်စမ်းသင့်ပါတယ်။

ZIP ထဲမှာ FFmpeg/ffprobe 7.1.1၊ Padauk fonts၊ UVR6 XLANCE MSR models (~1.6 GB) နဲ့ licenses ပါပါတယ်။
Download URL/revision
နဲ့ SHA-256 hash တွေကို [build_windows.py](../scripts/build_windows.py) မှာ pin ထားပါတယ်။
ပြည့်စုံတဲ့ verified resource files ရှိရင် ပြန် download မလုပ်ပါ။

Song files၊ lyrics/chords နဲ့ library database ကို ZIP ထဲ မထည့်ပါ။
Library နဲ့ user-imported lyrics/chords က user ရဲ့ computer ပေါ်မှာပဲ ရှိပါတယ်။ AI weights
တွေက Windows portable app ထဲ bundled ပါပါတယ်။ Build အချိန်မှာ models ကို
`.rom_docker/dl/windows/resources/models/uvr/` ထဲ verify လုပ်ပြီးမှ package လုပ်ပါတယ်။

## Windows စက်ပေါ်မှာ ကိုယ်တိုင် build ခြင်း

Python 3.11 x64 install ပြီး repository root ရဲ့ PowerShell မှာ—

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade -r .rom_docker/requirements-build.txt
.venv\Scripts\python.exe -m pip install torch==2.9.1 torchaudio==2.9.1 --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python.exe -m pip install -e '.[separation,dev]'
.venv\Scripts\python.exe scripts/build_windows.py
```

Output က `build/Rhythmokie-Windows-x86_64.zip` နဲ့ `.zip.sha256` ပါ။
Portable folder က `build/windows/Rhythmokie/` ပါ။ Build resources က
`.rom_docker/dl/windows/` ထဲ သိမ်းထားပါတယ်။ Package versions ကို portable folder ရဲ့
`installed-packages.txt` မှာ ကြည့်နိုင်ပါတယ်။

GUI executable က console subsystem နဲ့ build ပြီး console ကို အစပိုင်းမှာ hide လုပ်ပါတယ်။
ဒါကြောင့် frozen background worker ရဲ့ JSON stdout protocol ဆက်အလုပ်လုပ်ပါတယ်။
Windows executable က unsigned portable build ဖြစ်ပြီး installer/MSIX မဟုတ်ပါ။

References: [GitHub Actions artifacts](https://github.com/actions/upload-artifact),
[CUDA 12.8 PyTorch wheels](https://download.pytorch.org/whl/cu128/),
[FFmpeg distribution hash](https://github.com/microsoft/winget-pkgs/blob/master/manifests/g/Gyan/FFmpeg/7.1.1/Gyan.FFmpeg.installer.yaml),
[Padauk source](https://github.com/silnrsi/font-padauk/tree/306e1a9b83343829f62f6720103c9d86d86a262d).
