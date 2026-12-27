# Support Tab နဲ့ GPU Support Pack အသုံးပြုနည်း

Rhythmokie ရဲ့ base Linux AppImage မှာ default **Spleeter 2stems (CPU)**
weights (~78.6 MB) ပဲပါပြီး XLANCE MSR GPU models နဲ့ NVIDIA CUDA runtime ကို
မထည့်တော့ပါဘူး။ XLANCE MSR Multi-track / Vocals-only mode တွေကို သုံးချင်ရင်
**Support** tab က **Download GPU Support Pack** နဲ့ OS အလိုက် pack ကို
download/verify လုပ်ပြီးမှ ရွေးနိုင်ပါတယ်။

## Platform အလိုက် ပါဝင်မှု

| Platform / build | Base app ထဲမှာ | Support tab / GPU Support Pack |
| --- | --- | --- |
| Ubuntu 22.04 AppImage | Spleeter 2stems CPU ONNX weights | `ubuntu22` pack — XLANCE MSR models 8 ခု + CUDA runtime wheels |
| Ubuntu 26.04 AppImage | Spleeter 2stems CPU ONNX weights | `ubuntu26` pack — XLANCE MSR models 8 ခု + CUDA runtime wheels |
| Windows 11 portable ZIP | Spleeter + XLANCE MSR models + PyTorch CUDA runtime + UVR6 | `windows11` pack — instructions only (NVIDIA driver လမ်းညွှန်၊ CUDA wheels/models ထပ်မပါ) |
| Source install | Spleeter CPU default; optional Torch/Torchaudio | လိုအပ်တဲ့ verified weights ကို ပထမ separation ချိန် model cache ထဲ download လုပ်ပါတယ် |

Linux pack နှစ်ခုက တစ်ခုလျှင် ~4.77 GB ဖြစ်ပြီး Windows 11 pack က ~1 KB
instructions-only ဖြစ်ပါတယ်။ Linux pack ထဲမှာ `models/uvr/` အောက်က XLANCE MSR
models 8 ခု၊ licenses/catalog နဲ့ `site-packages/` အောက်က Torch/Torchaudio +
`nvidia-*` CUDA runtime libraries တွေ ပါပါတယ်။ Header files၊ test folders၊
`triton` နဲ့ `nvidia-cusolver` တို့ကို pack မထဲ မထည့်ပါဘူး။

## Support tab မှာ ဘာတွေမြင်ရမလဲ

Main window ရဲ့ tabs အစဉ်က—

1. `YouTube queue & library`
2. `Local audio tools`
3. `Audio Output`
4. `WiFi Stream`
5. `Support`
6. `About`

**Support** tab ထဲမှာ—

- ခေါင်းစဉ် `Support · GPU Support Pack`
- သတိပေးစာသား `Nvidia card ရှိမှ Download ပြုလုပ်ရန်ဖြစ်ပါသည်။`
  (ဒါက သတိပေးချက်သာဖြစ်ပြီး download ကို technical အရ ပိတ်ထားတာမဟုတ်ပါ)
- လက်ရှိ OS/bundle နဲ့ GPU အခြေအနေ—
  `Target: Ubuntu 26.04 · GPU ready` သို့မဟုတ်
  `Target: Ubuntu 26.04 · GPU not ready`
- Progress bar သုံးခု— `Download ZIP`, `Models (8 XLANCE MSR)`, `NVIDIA CUDA Driver`
  (တစ်ခုချင်းစီအတွက် ဂဏန်း percentage ပါ)
- Status message နဲ့ **Download GPU Support Pack** button
  (pack ရှိပြီးသားဆိုရင် **Re-download GPU Support Pack**)

`Audio Output`, `WiFi Stream`, `Support`, `About` tab တွေမှာ playback panel ကို
မပြပါဘူး။ Playback controls က `YouTube queue & library` နဲ့
`Local audio tools` tab နှစ်ခုမှာပဲ ပါပါတယ်။

## Target နဲ့ GPU ready/not ready status က runtime မှာ တွက်တာလား

**runtime မှာ တွက်တာပါ။** Build time မှာ သတ်မှတ်ထားတဲ့ static status မဟုတ်ပါဘူး။

`SupportTab.refresh()` က `support.status()` ကို ခေါ်ပြီး—

```python
info = support.status()
platform_label.setText(
    f"Target: {info['label']} · {'GPU ready' if info['ready'] else 'GPU not ready'}"
)
```

အဲဒီထဲက တွက်ချက်မှုတွေက—

- `platform_key()` — လက်ရှိ run နေတဲ့ OS ရဲ့ `/etc/os-release` (သို့မဟုတ်
  `RHYTHMOKIE_OS_RELEASE`) ကို ဖတ်ပြီး `ubuntu22`, `ubuntu26`, `windows11` စသဖြင့်
  ရွေးပါတယ်။ Windows မှာ `platform.system() == "Windows"` ဆိုရင် `windows11` ဖြစ်ပါတယ်။
- `config_for(key)` — bundled `src/rhythmokie/resources/gpu_support.json` ထဲက
  အဲဒီ OS အတွက် `label`, URL, SHA-256, size ကို ဖတ်ပါတယ်။
- `installed_info(key)` — user data folder ထဲမှာ pack ထည့်ပြီးလား၊ `installed.json`,
  `torch`/`torchaudio`, XLANCE `.ckpt` 8 ခု (သို့မဟုတ် Windows instructions-only pack
  အတွက် `README.txt`) ရှိလား စစ်ပါတယ်။
- `gpu_available()` — runtime မှာ `nvidia-smi -L` ကို run လုပ်ပြီး NVIDIA GPU/driver
  အလုပ်လုပ်လား စစ်ပါတယ်။
- `ready = installed and gpu_available()` ဖြစ်ပါတယ်။

ဒါကြောင့် **GPU Support Pack မထည့်ရသေးရင်** သို့မဟုတ် **`nvidia-smi` မရှိရင် /
NVIDIA driver အဆင်မပြေရင်** `GPU not ready` ပြပါတယ်။ Pack ထည့်ပြီး driver ရလာပြီး
app ကို ပြန်ဖွင့်ရင် (သို့မဟုတ် download ပြီးဆုံးရင်) `GPU ready` ဖြစ်သွားပါတယ်။
Support tab က status ကို app စဖွင့်ချိန်နဲ့ download ပြီးဆုံးချိန်မှာ refresh လုပ်ပါတယ်။
App ဖွင့်ထားစဉ် driver သို့မဟုတ် pack ကို အပြင်ကနေ ပြောင်းခဲ့ရင် app ကို ပြန်ဖွင့်ပြီး
status အသစ်ကို ယူပါ။

### Build target နဲ့ Support target မတူနိုင်တဲ့အကြောင်း

AppImage filename နဲ့ `build-info.json` ထဲက OS က **builder image target OS**
(ဥပမာ Ubuntu 26.04) ဖြစ်ပြီး filename မှာ git tag/version လည်း ပါပါတယ်။
Support tab ရဲ့ `Target:` က **AppImage run နေတဲ့ host OS** ကို ဖတ်တာပါ။ ဥပမာ Ubuntu 26.04
builder နဲ့ ထုတ်ထားတဲ့ AppImage ကို Ubuntu 22.04
host ပေါ် run ရင် Support tab က `Ubuntu 22.04` ကို ပြပြီး `ubuntu22` pack ကို ရွေးပါလိမ့်မယ်။

Build time မှာ စီစဉ်ထားတာတွေက—

- `gpu_support.json` ထဲက OS အလိုက် `label`, `filename`, `url`, `sha256`, `size`,
  `instruction_only` metadata
- `support.py` / `support_tab.py` code နဲ့ `tests/test_support.py`
- AppImage/portable build မှာ `gpu_support.json` ကို `rhythmokie/resources` ထဲ
  `--add-data` နဲ့ ထည့်ခြင်း
- `.rom_docker/build_gpu_support_packs.py` နဲ့ pack ZIP/metadata ဖန်တီးခြင်း

ဒါပေမဲ့ `GPU ready` / `GPU not ready` status ကို build time မှာ JSON ထဲ သိမ်းမထားပါဘူး။
`gpu_support.json` ကို ပြင်ရင် (ဥပမာ URL/SHA-256 update) AppImage ကို ပြန် build ရပါမယ်;
မပြန် build ဘဲ စမ်းချင်ရင် အောက်က environment override တွေကို သုံးနိုင်ပါတယ်။

## GPU မရှိရင်လည်း download/checksum စစ်လို့ရလား

**ရပါတယ်။** Support tab ရဲ့ download button ကို disable လုပ်တာက
`_downloading` ဖြစ်နေတဲ့အချိန် တစ်ခုတည်းပါ။ `gpu_available()` ကို download button
သို့မဟုတ် `download_and_install()` မှာ မစစ်ပါဘူး။ URL နဲ့ SHA-256 ရှိရုံနဲ့
download/verify/install လုပ်ပါတယ်။

ဒါကြောင့် NVIDIA GPU မရှိတဲ့စက်မှာ—

- ZIP ကို download လုပ်ပြီး ZIP တစ်ခုလုံးရဲ့ SHA-256 နဲ့ manifest ထဲက file
  တစ်ခုချင်းစီရဲ့ SHA-256 တွေကို စစ်နိုင်ပါတယ်။
- Checksum မကိုက်ရင် error ပြပြီး partial ZIP နဲ့ temp folder ကို ဖျက်ပါတယ်။
- စစ်ဆေးမှုအောင်မြင်ရင် pack ကို user data folder ထဲ install လုပ်ပြီး `installed.json`
  သိမ်းပါတယ်။
- ဒါပေမယ့် `nvidia-smi` မရှိ/မအလုပ်လုပ်ရင် Support tab က `GPU not ready` ကို
  ဆက်ပြပါတယ်။ XLANCE MSR model options တွေလည်း disable ဖြစ်နေပါမယ်။
- Pack က ~4.77 GB ဖြစ်ပြီး download လုပ်ထားတဲ့ ZIP နဲ့ extract လုပ်နေတဲ့ temp folder
  နှစ်ခုလုံး ခဏတပြိုင်တည်းရှိနေတာမို့ disk free space အနည်းဆုံး **~10 GB** ထားပါ။
  `download_and_install()` က manifest file sizes နဲ့ 64 MiB buffer ကို စစ်ပြီး
  မလုံလောက်ရင် install မစခင် error ပြပါတယ်။

## Download/checksum/install အလုပ်လုပ်ပုံ

1. **Download URL ရှာခြင်း** — `direct_download_url()` က Google Drive
   `drive.google.com/file/d/<id>/view...` link ကို direct download URL အဖြစ်
   ပြောင်းပြီး `_open_download()` က confirmation form/cookie နဲ့ redirect တွေကို
   လိုက်ပါတယ်။ Direct `http(s)` link ကိုလည်း သုံးနိုင်ပါတယ်။ HTML page ပြန်ရင်
   link မှားနေတာ သို့မဟုတ် Drive sharing permission မပါတာကို error ပြပါတယ်။
2. **Streaming download** — `.rom_docker` မဟုတ်ဘဲ pack root ရဲ့ parent ထဲက
   `.<key>.download.part` ထဲကို 1 MiB block နဲ့ ရေးပြီး SHA-256 ကို တစ်ချိန်တည်း
   တွက်ပါတယ်။ Progress ကို `download` stage အောက်မှာ ပြပါတယ်။
3. **ZIP checksum စစ်ခြင်း** — download size နဲ့ `gpu_support.json` ထဲက `size` ကို
   နှိုင်းယှဉ်ပြီး ZIP တစ်ခုလုံးရဲ့ SHA-256 ကို config ထဲက `sha256` နဲ့ စစ်ပါတယ်။
   မကိုက်ရင် error ပြီး partial ZIP ကို ဖျက်ပါတယ်။
4. **Manifest စစ်ခြင်း** — `manifest.json` ရဲ့ `schema == 1`, `platform` က key နဲ့
   ကိုက်ခြင်း၊ file path များ absolute/`..`/backslash မပါခြင်းကို စစ်ပါတယ်။
5. **File တစ်ခုချင်းစီ checksum စစ်ခြင်း** — temp folder ထဲ extract လုပ်ရင်း
   file size နဲ့ SHA-256 ကို manifest entry နဲ့ စစ်ပါတယ်။ Models/driver progress
   bar တွေက group file bytes အလိုက် တိုးပါတယ်။
6. **Atomic install** — အားလုံးအောင်မြင်မှ `installed.json` ရေးပြီး
   (`sha256`, `platform`, `label`, `version`, `instruction_only`, `library_dirs`,
   `installed_at` စသည်) temp folder ကို pack root အဖြစ် rename လုပ်ပါတယ်။
   Error ဖြစ်ရင် partial ZIP နဲ့ temp folder ကို ဖျက်ပါတယ်။
7. **Worker ဆီ ပေးပို့ခြင်း** — pack install ပြီး `instruction_only` မဟုတ်ရင်
   `worker_env_overrides()` က worker process အတွက် `PYTHONPATH`,
   `RHYTHMOKIE_GPU_SITE_PACKAGES`, `RHYTHMOKIE_UVR_MODELS`, `LD_LIBRARY_PATH` (Windows မှာ
   `PATH`) တွေကို သတ်မှတ်ပါတယ်။ Worker ထဲမှာ `activate_worker_pack()` က
   `site-packages` နဲ့ model folder ကို sys.path/env ထဲ ထည့်ပါတယ်။ ဒါကြောင့်
   system Python သို့မဟုတ် AppImage ကို မပြင်ဘဲ pack ကို သီးခြားသုံးနိုင်ပါတယ်။

## အသုံးပြုနည်း

1. NVIDIA GPU ရှိရင် OS အတွက် ကိုက်ညီတဲ့ official NVIDIA driver ကို အရင် install
   လုပ်ပါ။ Linux မှာ CUDA 12.8 ကို ထောက်ပံ့တဲ့ driver လိုပါတယ်။ CUDA Toolkit
   သီးခြား install လုပ်ရန် မလိုပါ။
2. Terminal မှာ `nvidia-smi -L` ကို run ပြီး GPU/driver အလုပ်လုပ်ကြောင်း စစ်ပါ။
3. Rhythmokie ကို ဖွင့်ပြီး **Support** tab ကို သွားပါ။
   `Target: ...` နဲ့ `GPU not ready`/`GPU ready` ကို တွေ့ရပါမယ်။
4. **Download GPU Support Pack** ကိုနှိပ်ပါ။ Download, models verify/install,
   driver verify/install တို့ရဲ့ ဂဏန်း percent တွေကို ကြည့်ပါ။ Window ပိတ်မထားပါနဲ့။
5. Download ပြီးဆုံးပြီး checksum အားလုံးအောင်မြင်ရင် status message ပြောင်းပြီး
   GPU models option တွေ (Support tab ရဲ့ `gpu_ready_changed` signal ကတစ်ဆင့်)
   enable ဖြစ်ပါလိမ့်မယ်။ `YouTube queue & library` / `Local audio tools` ရဲ့
   **Model** selector မှာ **XLANCE MSR Multi-track (NVIDIA GPU)** သို့မဟုတ်
   **XLANCE MSR Vocals-only (NVIDIA GPU)** ကို ရွေးနိုင်ပါပြီ။
6. GPU မရှိရင် download/checksum စစ်လို့ရပေမဲ့ status က `GPU not ready` ဆက်ဖြစ်နေပြီး
   GPU models option တွေ disable ဖြစ်နေပါမယ်။ ဒီအခြေအနေမှာ default
   **Spleeter 2stems (CPU)** ကို ဆက်သုံးပါ။

Windows 11 မှာ Support tab က pack ကို download လုပ်ရင် instructions-only ZIP (~1 KB)
ရပြီး `README.txt` ထဲက NVIDIA driver လမ်းညွှန်အတိုင်း လုပ်ပြီး app ကို ပြန်ဖွင့်ပါ။
Windows portable app ထဲမှာ UVR models နဲ့ CUDA PyTorch runtime ပါပြီးသားမို့ pack က
သီးခြား wheels/models မပို့ပါဘူး။

## Pack သိမ်းထားတဲ့နေရာနဲ့ Environment Variables

Default pack root—

- Linux: `${XDG_DATA_HOME:-~/.local/share}/rhythmokie/gpu-support/<key>/`
  (ဥပမာ `~/.local/share/rhythmokie/gpu-support/ubuntu26/`)
- Windows: `%APPDATA%\Rhythmokie\gpu-support\<key>\`

Pack root အောက်မှာ `installed.json`, `models/uvr/MDX_Net_Models/*.ckpt`,
`site-packages/` (torch/torchaudio/nvidia) နဲ့ Windows pack အတွက် `README.txt` ရှိပါတယ်။
AppImage/Windows portable uninstall လုပ်ရင် ဒီ folder ကိုလည်း ဖျက်နိုင်ပါတယ်။

Debug/testing override တွေ—

| Environment variable | အလုပ်လုပ်ပုံ |
| --- | --- |
| `RHYTHMOKIE_GPU_SUPPORT_URL` သို့မဟုတ် `RHYTHMOKIE_GPU_SUPPORT_URL_<KEY>` | Config URL ကို override (ဥပမာ `..._UBUNTU26`, `..._WINDOWS11`) |
| `RHYTHMOKIE_GPU_SUPPORT_SHA256` / `..._SHA256_<KEY>` | Expected SHA-256 ကို override |
| `RHYTHMOKIE_GPU_SUPPORT_SIZE` / `..._SIZE_<KEY>` | Expected byte size ကို override |
| `RHYTHMOKIE_GPU_PACK_ROOT` | Pack root အသစ် (`<root>/<key>`) သတ်မှတ် |
| `RHYTHMOKIE_OS_RELEASE` | `/etc/os-release` အစား ဖတ်မယ့် file path |
| `RHYTHMOKIE_GPU_PACK`, `RHYTHMOKIE_GPU_SITE_PACKAGES`, `RHYTHMOKIE_UVR_MODELS` | Worker ထဲ pack paths ကို သတ်မှတ်ရန် (runtime က အလိုလျောက် ထည့်ပေးပါတယ်) |

## GPU Support Pack ကို build/update လုပ်ခြင်း (maintainers)

Pack ZIP တွေကို repository root မှာ အောက်ပက command နဲ့ ဖန်တီးပါ—

```bash
cd ~/Desktop/Git/rhythmokie
python3 .rom_docker/build_gpu_support_packs.py \
  --platforms ubuntu22 ubuntu26 windows11
```

လိုအပ်တဲ့ input တွေ—

- `.rom_docker/torch-wheels/ubuntu22/` နဲ့ `.rom_docker/torch-wheels/ubuntu26/` —
  `bash .rom_docker/prepare_torch_cache.sh ubuntu22 ubuntu26` နဲ့ ရယူထားတဲ့ verified
  CUDA wheels (torch/torchaudio + `nvidia-*` + dependency wheels)။
- `.rom_docker/dl/gpu-support/assets/uvr/` — XLANCE MSR `.ckpt` 8 ခု၊ license/catalog။
  မရှိရင် `.rom_docker/prepare_uvr_assets.py --source . --destination
  .rom_docker/dl/gpu-support/assets/uvr` နဲ့ ရယူနိုင်ပါတယ်။
- Python 3.11+ (script က သီးခြား package မလိုပါ; `zipfile`/`hashlib` stdlib သာ သုံးပါတယ်)။

Output က `.rom_docker/dl/gpu-support/` ထဲမှာ—

- `Rhythmokie-GPU-Support-Ubuntu22.04.zip` နဲ့ `.zip.sha256`
- `Rhythmokie-GPU-Support-Ubuntu26.04.zip` နဲ့ `.zip.sha256`
- `Rhythmokie-GPU-Support-Windows11.zip` နဲ့ `.zip.sha256` (instructions only)

Script က ZIP ကို `.part` နာမည်နဲ့ ရေးပြီး အပြီးမှ rename လုပ်ကာ
`src/rhythmokie/resources/gpu_support.json` ထဲက `filename`, `size`, `sha256`,
`instruction_only`, `label` တွေကို update လုပ်ပါတယ်။ ရှိပြီးသား `url` ကို မဖျက်ဘဲ
ထိန်းထားပါတယ်။

Pack ZIP တွေကို Google Drive စတဲ့ host ပေါ်တင်ပြီးရင် `gpu_support.json` ထဲက
သက်ဆိုင်ရာ `packs.<key>.url` ကို update ပါ။ Google Drive မှာ “Anyone with the link”
share လုပ်ထားပြီး normal file share link (`/file/d/<id>/view?usp=sharing`) ကို
ထည့်နိုင်ပါတယ်; app က runtime မှာ direct download URL သို့ ပြောင်းပါတယ်။
`gpu_support.json` ကို ပြင်ပြီးရင် AppImage (Linux) သို့မဟုတ် Windows portable ZIP ကို
ပြန် build ရပါမယ်။ URL/SHA/size တွေကို rebuild မလုပ်ဘဲ စမ်းချင်ရင် အပေါ်က
`RHYTHMOKIE_GPU_SUPPORT_*` environment variable တွေကို သုံးပါ။

Pack ZIP ကြီးတွေကို git မထည့်ပါနဲ့—`.rom_docker/dl/` က `.gitignore` မှာ ignore
ထားပြီးသားဖြစ်ပါတယ်။

## ပြဿနာဖြေရှင်းခြင်း

- **`Download link မသတ်မှတ်ရသေးပါ` / `SHA-256 ... မသတ်မှတ်ရသေးပါ`** —
  `gpu_support.json` ထဲက အဲဒီ OS အတွက် `url`/`sha256` မပါခြင်း သို့မဟုတ် မပြည့်စုံခြင်း
  ဖြစ်ပါတယ်။ JSON ကို update ပြီး app build ပြန်လုပ်ပါ။
- **Checksum မကိုက်ပါ** — Upload လုပ်ထားတဲ့ ZIP နဲ့ config ထဲက `sha256`/`size`
  တူရပါမယ်။ ပြန် download လုပ်ပြီး ထပ်စမ်းပါ။ မှားနေတဲ့ partial ZIP ကို app က
  အလိုလျောက် ဖျက်ပါတယ်။
- **HTML page ပြန်လာပါတယ်** — Google Drive link ကို file share link အဖြစ်
  “Anyone with the link” permission နဲ့ ထည့်ပါ၊ သို့မဟုတ် direct download URL သုံးပါ။
  Drive confirmation form/cookie ကို app က handle လုပ်ပါတယ်။
- **Disk space မလုံလောက်ပါ** — Pack ~4.77 GB အတွက် download + extract နှစ်ခုလုံးအတွက်
  ~10 GB လွတ်ထားပါ။
- **Pack install ပြီးသားဖြစ်ပေမဲ့ `GPU not ready`** — `nvidia-smi -L` ကို run ပြီး
  NVIDIA driver/GPU ကို စစ်ပါ။ Driver မရှိရင် official NVIDIA driver install လုပ်ပြီး
  app ကို ပြန်ဖွင့်ပါ။ Linux မှာ CUDA 12.8 ကို ထောက်ပံ့တဲ့ driver လိုပါတယ်။
- **GPU မရှိဘဲ download လုပ်ချင်တယ်** — ရပါတယ်။ Support tab က download/checksum
  စစ်နိုင်ပါတယ်; ဒါပေမဲ့ GPU models option တွေက `GPU ready` မဖြစ်မချင်း disable
  ဖြစ်နေပါမယ်။
- **Support tab က `Ubuntu 22.04` ပြနေတယ်၊ ကျွန်တော် AppImage filename က 26.04** —
  Support target က runtime host OS `/etc/os-release` ကို ဖတ်တာပါ။
  AppImage filename က builder target OS နဲ့ git tag/version ဖြစ်ပါတယ်။
- **Windows 11 pack က ~1 KB ပဲ** — မှန်ပါတယ်။ Windows pack က driver instructions
  only ဖြစ်ပြီး Windows portable app ထဲမှာ XLANCE weights နဲ့ CUDA runtime ပါပြီးသားပါ။

## ဆက်စပ်ဖိုင်များ

- `src/rhythmokie/support.py` — OS detection, config/env override, pack verify/install,
  runtime status, worker env overrides
- `src/rhythmokie/ui/support_tab.py` — Support tab UI, download worker, progress bars
- `src/rhythmokie/resources/gpu_support.json` — OS pack metadata (URL/SHA/size/label)
- `.rom_docker/build_gpu_support_packs.py` — pack ZIP builder
- `.rom_docker/prune_bundle.py` — bundled runtime headers/tests/unused modules ဖျက်ခြင်း
- `tests/test_support.py`, `tests/test_ui.py`, `tests/test_build_artifacts.py`

ဆက်စပ် guides — [AppImage build](02_how_to_build_appimage.md),
[Windows build](06_windows_build.md), [အသုံးပြုနည်း](07_how_to_use.md),
[AI models](05_ai_models.md), [QA](03_qa.md)။
