# Rhythmokie

သီချင်းထဲက vocal ဖျောက်ခြင်း၊ rhythm ခွဲထုတ်ခြင်းနဲ့ chord လေ့ကျင့်ခြင်းအတွက်
Python / PySide6 desktop app ဖြစ်ပါတယ်။ Demucs pretrained model ကို သုံးထားပါတယ်။
Model အသစ် train လုပ်ဖို့ မလိုပါ။ Audio ကို server ပေါ် upload မလုပ်ပါ။

## Ubuntu setup (Python 3.10–3.12)

FFmpeg လိုပါတယ်။ မရှိရင် အရင် install လုပ်ပါ။

```bash
sudo apt install ffmpeg
bash scripts/setup.sh
source .venv/bin/activate
rhythmokie
```

`setup.sh` က project ရဲ့ `.venv` ထဲမှာ CPU PyTorch နဲ့ dependencies တွေ install လုပ်ပါတယ်။
PyTorch / Torchaudio ကို compatible ဖြစ်တဲ့ 2.5.1 pair နဲ့ သတ်မှတ်ထားပါတယ်။
ပထမ setup နဲ့ ပထမ model သုံးချိန်မှာ internet နဲ့ disk space လိုပါတယ်။
Model weights download ပြီးရင် local audio ကို offline process လုပ်နိုင်ပါတယ်။
CPU ပေါ်မှာ သီချင်းအရှည်နဲ့ စက်အင်အားပေါ်မူတည်ပြီး မိနစ်အနည်းငယ် သို့မဟုတ် ပိုကြာနိုင်ပါတယ်။

Manual setup:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e '.[separation,dev]'
python -m rhythmokie
```

NVIDIA GPU အတွက် CPU wheel install command အစား ကိုယ့် driver နဲ့ကိုက်ညီတဲ့
PyTorch 2.5.1 / Torchaudio 2.5.1 CUDA wheels ကို install လုပ်ပါ။ App ထဲမှာ Auto သို့မဟုတ်
NVIDIA CUDA ကို ရွေးနိုင်ပါတယ်။ CUDA မရရင် CPU ကို ရွေးပါ။

## YouTube queue နဲ့ သိမ်းထားတဲ့ သီချင်းများ

1. App ဖွင့်ပြီး **YouTube queue & library** tab မှာ YouTube video link တွေကို
   **တစ်ကြောင်းတစ်ခု** paste လုပ်ပါ။ **Add to queue** ကိုနှိပ်ပါ။
2. **Start / Resume** ကိုနှိပ်ပါ။ သီချင်းတွေကို တစ်ပုဒ်ချင်း audio download → vocal ဖျောက် →
   chord/key/BPM ခန့်မှန်း → **Ready** အဖြစ် သိမ်းပါတယ်။ Video ကို download/display မလုပ်ပါ။
3. Ready ဖြစ်တဲ့ သီချင်းကို ရွေးပြီး **ရွေးဆိုမယ် / Sing selected** နှိပ်ပါ
   (သို့မဟုတ် row ကို double-click လုပ်ပါ)။ Instrumental အသံဖွင့်ပြီး လက်ရှိ chord ကို
   စာလုံးကြီးနဲ့ ပြပါတယ်။ Timestamp ပါတဲ့ chord table နဲ့ seek လည်း သုံးနိုင်ပါတယ်။
4. Queue က နောက်သီချင်းကို ပြင်ဆင်နေချိန်မှာ ready ဖြစ်ပြီးသားပုဒ်ကို ရွေးဆိုနိုင်ပါတယ်။

Default library က **`~/Music/Rhythmokie/library`** ပါ။ **Choose folder** နဲ့ ပြောင်းနိုင်ပြီး
နောက် app ဖွင့်ရင် နောက်ဆုံးရွေးထားတဲ့ library ကို ပြန်ဖွင့်ပါတယ်။ Download လုပ်ထားတဲ့ audio၊
instrumental WAV၊ chords JSON နဲ့ queue စာရင်းအားလုံး library folder ထဲမှာ သိမ်းပါတယ်။
Ready ဖြစ်ပြီးသားပုဒ်တွေကို offline ပြန်ဖွင့်နိုင်ပါတယ်။ WAV/stem cache တွေအတွက် disk space လိုပါတယ်။

- **Pause after current** က လက်ရှိပုဒ်ကို အပြီးလုပ်ပြီး queue ကို ရပ်ပါတယ်။
- **Cancel current** က လက်ရှိပုဒ်ကို ရပ်ပြီး queue run နေဆဲဆို နောက်ပုဒ်ကို ဆက်လုပ်ပါတယ်။
- Download/processing error ဖြစ်ရင် **Failed** နဲ့ details ပြပြီး နောက်ပုဒ်ကို ဆက်လုပ်ပါတယ်။
  **Retry selected** နဲ့ ပြန်ကြိုးစားနိုင်ပါတယ်။ Retry မှာ လက်ရှိ Model/Device ကို သုံးပါတယ်။
- **Skip queued** နဲ့ မလုပ်ချင်တဲ့ pending သီချင်းကို skip လုပ်နိုင်ပါတယ်။
- App ပိတ်လိုက်ရင် လက်ရှိပုဒ်ကို cancel လုပ်ပြီး စာရင်းကို သိမ်းထားပါတယ်။
  Crash ဖြစ်သွားတဲ့ unfinished jobs ကို ပြန်ဖွင့်ချိန် Queued အဖြစ် ပြန်ထားပါတယ်။
  Queue ကို ဆက်လုပ်ဖို့ **Start / Resume** နှိပ်ပါ။
- တူညီတဲ့ video link တွေကို duplicate မထည့်ပါ။ Video link ထဲမှာ `list=` ပါရင်လည်း
  အဲဒီ video တစ်ပုဒ်ပဲ ယူပါတယ်။ Playlist-only link မဟုတ်ဘဲ video link တစ်ခုချင်း ထည့်ပါ။
- Live/upcoming streams နဲ့ 30 မိနစ်ထက်ရှည်တဲ့ video တွေကို လက်မခံပါ။
  Private/unavailable video၊ network error တွေကို Failed အဖြစ် ပြပါတယ်။
- YouTube audio extraction အတွက် [yt-dlp](https://github.com/yt-dlp/yt-dlp#embedding-yt-dlp)
  ကို သုံးပါတယ်။ လက်ရှိ Python 3.10 environment မှာ run နိုင်ပေမဲ့ setup အသစ်အတွက်
  Python 3.11–3.12 ကို သုံးပါ။

Library တစ်ခုကို app window တစ်ခုကပဲ queue run လုပ်နိုင်ပါတယ်။ Local audio processing နဲ့
YouTube processing ကိုလည်း တစ်ပြိုင်နက်မလုပ်အောင် ထိန်းထားပါတယ်။

## Local audio အသုံးပြုနည်း

1. **Local audio tools** tab ရဲ့ **Open song** နဲ့ MP3, WAV, FLAC, M4A စတဲ့ audio file ရွေးပါ။
2. **Export folder** ရွေးပါ။ Default က `~/Music/Rhythmokie` ပါ။
3. လိုချင်တဲ့ action ကို နှိပ်ပါ။
   - **Remove vocal** → drums + bass + other ပါတဲ့ instrumental WAV။
   - **Extract rhythm** → drums + bass WAV။
   - **Chords · Key · BPM** → instrumental WAV၊ ခန့်မှန်း key/BPM၊ timestamp ပါတဲ့ chord table နဲ့ `chords.json`။
   - **Remove rhythm** → vocals + other instruments WAV။
4. Track dropdown မှာ original/result ကို ရွေးပြီး Play နဲ့ နားထောင်ပါ။
   Chord row ကို double-click လုပ်ရင် အဲဒီအချိန်ကို seek လုပ်ပါတယ်။
5. **Open exports** နဲ့ ထွက်လာတဲ့ 24-bit WAV / JSON ဖိုင်တွေကို ဖွင့်နိုင်ပါတယ်။

ဒီဗားရှင်းမှာ **rhythm = drums + bass** လို့ သတ်မှတ်ထားပါတယ်။ Guitar/piano accompaniment က
`other` ထဲမှာ ပါပါတယ်။ Remove rhythm လုပ်ရင် guitar/piano လို instrument တွေ ကျန်နိုင်ပါတယ်။

## Processing နဲ့ ကန့်သတ်ချက်များ

- UI ကနေ သီးခြား worker process နဲ့ model ကို run ပါတယ်။ **Cancel** နဲ့ ရပ်နိုင်ပြီး
  window ပိတ်ရင် လက်ရှိ job ကို ရပ်ပါတယ်။ Linux မှာ FFmpeg child process ကိုပါ ရပ်ပါတယ်။
- Song content + model အလိုက် float WAV stems ကို Qt ရဲ့ application cache folder ထဲ သိမ်းပါတယ်။
  တူညီတဲ့ သီချင်းနဲ့ model အတွက် stem ပြန်ခွဲစရာ မလိုပါ။ Standard နဲ့ Fine-tuned model cache မတူပါ။
- `htdemucs` က default ပါ။ `htdemucs_ft` က model ensemble ဖြစ်လို့ ပိုနှေးပါတယ်။
- Vocals/reverb/percussion တွေ 100% လုံးဝပျောက်မယ်လို့ အာမမခံနိုင်ပါ။
- Chords က chroma template matching နဲ့ ခန့်မှန်းထားတဲ့ **major/minor triads** ပဲ ဖြစ်ပါတယ်။
  Seventh, suspended, diminished စတဲ့ chords တွေအတွက် dedicated chord model လိုပါတယ်။
  `N` က ရှင်းလင်းတဲ့ chord မတွေ့တာပါ။ Template match score က မှန်ကန်နိုင်ခြေ probability မဟုတ်ပါ။
  Key နဲ့ BPM လည်း ခန့်မှန်းချက်ပါ။ Tempo half/double ဖြစ်နိုင်ပါတယ်။
- Analysis က vocal ဖျောက်ထားတဲ့ instrumental တစ်ခုလုံးကို သုံးပါတယ်။
- File တစ်ခုအရှည် 30 မိနစ်အထိ လက်ခံပါတယ်။ Audio တစ်ပုဒ်လုံးနဲ့ stems တွေ RAM ထဲ
  တင်တဲ့အတွက် သီချင်းရှည်ရင် RAM နဲ့ disk space ပိုလိုပါတယ်။
- Cancel/crash အချိန် incomplete temporary/cache/export folders ကျန်နိုင်ပါတယ်။
  Completed manifest မရှိတဲ့ cache ကို နောက် job မှာ ပြန်မသုံးပါ။ App ပိတ်ထားချိန်မှာ
  application cache ထဲက `rhythmokie-*` temporary folders တွေကို ဖျက်နိုင်ပါတယ်။

## Development

```bash
source .venv/bin/activate
python -m pytest
python -m ruff check .
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_ui.py
```

ပုံမှန် tests တွေက model download မလုပ်ပါ။ Cached synthetic stems နဲ့ remix/export,
chord estimation, invalid inputs, worker protocol နဲ့ Qt UI state/cancellation ကို စစ်ပါတယ်။
YouTube downloader adapter ကို fixture နဲ့ စစ်ပြီး၊ queue order, pause/cancel/retry,
duplicate links, library persistence/recovery နဲ့ ready song ရွေးဆိုခြင်းကိုလည်း စစ်ပါတယ်။
Real model smoke test အတွက် (ပထမ run မှာ model download လုပ်ပါမယ်):

```bash
python scripts/smoke_separation.py
```

```text
src/rhythmokie/
  __main__.py          App entry point
  ui/main_window.py    File/actions/player/chord table
  ui/jobs.py           Qt async process controller
  ui/library_panel.py  YouTube list, queue controls and ready song selection
  ui/queue.py          Sequential queue and exclusive library lock
  library.py           SQLite library, saved paths and recovery
  worker.py            JSON progress/result protocol
  engine/audio.py      FFmpeg decoding and WAV mixing
  engine/separator.py  Demucs inference
  engine/analysis.py   Key/BPM/chord estimates
  engine/pipeline.py   Cache and per-job exports
  engine/youtube.py    Audio-only YouTube downloader
  engine/prepare.py    Download → instrumental + chords → ready library item
```

Reference APIs: [Demucs](https://github.com/facebookresearch/demucs),
[Qt media player](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaPlayer.html),
[librosa](https://librosa.org/doc/latest/index.html).
