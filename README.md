# Rhythmokie

သီချင်းထဲက vocal / rhythm guitar ဖျောက်ထည့်ခြင်းနဲ့ chord + lyrics ကြည့်ဆိုခြင်းအတွက်
Python / PySide6 desktop app ဖြစ်ပါတယ်။ Demucs pretrained model ကို သုံးထားပါတယ်။
Model အသစ် train လုပ်ဖို့ မလိုပါ။ Audio ကို server ပေါ် upload မလုပ်ပါ။

Container image ကို [`docker build` guide](readme/01_how_to_build_docker_image.md) အတိုင်း
တည်ဆောက်ပါ။ Python modules၊ build tools နဲ့ AI model weights တွေကို image ထဲမှာ ကြိုထည့်ပါတယ်။
ပြီးရင် [`docker run` နဲ့ AppImage build နည်း](readme/02_how_to_build_appimage.md) ကို သုံးပါ။
Windows အတွက် [GitHub Actions build guide](readme/06_windows_build.md) ရှိပါတယ်။
Lyrics/chords user data ကို image ထဲမထည့်ဘဲ user စက်မှာပဲ သိမ်းပါတယ်။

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
2. **Start / Resume** ကိုနှိပ်ပါ။ သီချင်းတွေကို တစ်ပုဒ်ချင်း audio download → vocal ခွဲ →
   rhythm guitar ခွဲ → chord/key/BPM ခန့်မှန်း → **Ready** အဖြစ် သိမ်းပါတယ်။
   Video ကို download/display မလုပ်ပါ။
3. Ready ဖြစ်တဲ့ သီချင်းကို ရွေးပြီး **ရွေးဆိုမယ် / Sing selected** နှိပ်ပါ
   (သို့မဟုတ် row ကို double-click လုပ်ပါ)။ သီချင်းတစ်ပုဒ်လုံးရဲ့ **chord + lyrics** ကို
   window အသစ်မှာ ပြပြီး instrumental အသံဖွင့်ပါတယ်။ လက်ရှိ chord နဲ့ lyric line ကို highlight လုပ်ပါတယ်။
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

## Song controls သုံးခု

- **Vocal: On / Off** — မူလအဆိုတော်အသံ ထည့်/ဖျောက်ပါ။
- **Rhythm: On / Off** — rhythm guitar တီးခတ်မှု ထည့်/ဖျောက်ပါ။ Lead guitar parts တွေကို
  မဖျောက်ဘဲ rhythm-guitar estimate ကိုပဲ မူလသီချင်းထဲက နုတ်ပါတယ်။
- **Sing selected** — သီချင်းတစ်ပုဒ်လုံးရဲ့ chord နဲ့ lyrics ကို window အသစ်မှာ ကြည့်ဆိုပါ။

Toggle ပြောင်းချိန် သီချင်းကို အစက ပြန်မဖွင့်ဘဲ လက်ရှိအချိန်ကနေ ဆက်ပါတယ်။
Window အသစ်ထဲမှာလည်း Vocal/Rhythm controls နဲ့ Play/Pause၊ **Stop** ပါပါတယ်။ Stop က
playback ကိုရပ်ပြီး အချိန်ကို အစပြန်ထားပါတယ်။ Space နဲ့ Play/Pause
လုပ်နိုင်ပြီး အချိန်ကိုနှိပ်ကာ seek လုပ်နိုင်ပါတယ်။

Rhythm guitar ကို `htdemucs_6s` နဲ့ guitar အရင်ခွဲပြီး **Dry Paint Dealer Undr Lead/Rhythm
HTDemucs** နဲ့ ထပ်ခွဲပါတယ်။ Model က သီချင်းထဲကနေ အလိုအလျောက် ခွဲတာပါ။
Lead 1/2 အပါအဝင် lead parts တွေ ရောပါနိုင်သေးလို့ သီချင်းတစ်ပုဒ်ချင်းရဲ့ ရလဒ်ကို နားထောင်စစ်ပါ။
Model checkpoint source: [community model archive](https://huggingface.co/noblebarkrr/mvsepless_resources/tree/main/htdemucs)။

Main window ရဲ့ **သီချင်းစာသားရှာရန်** က [StudioMaj7 songs](https://studiomaj7.com/songs)
ကို browser မှာ ဖွင့်ပေးပါတယ်။ သီချင်းကို Sing selected နဲ့ဖွင့်ပြီး optional link field ထဲမှာ
`https://studiomaj7.com/songs/2156/` လို song URL ထည့်ကာ **Load chords / lyrics** နှိပ်ပါ။
Link ကို အောက်က **Chords / lyrics for** မှာပြထားတဲ့ လက်ရှိသီချင်းနဲ့ ဆက်စပ်သိမ်းပါတယ်။

Link မထည့်ထားရင် **lyrics မပါဘဲ AI chords ပဲပြပါတယ်**။ Link ထည့်ထားရင် မူရင်း lyrics/chords
နဲ့ AI ခန့်မှန်း chord timeline နှစ်မျိုးကို ခွဲပြပြီး လက်ရှိ chord တွေကို animate/highlight လုပ်ပါတယ်။
စာမျက်နှာမှာ timestamps မပါလို့ sheet chord အချိန်ကို AI chord အစဉ်နဲ့ ခန့်မှန်းချိန်ညှိပါတယ်။
မကိုက်ရင် စာကြောင်းရွေးပြီး **ဒီစာကြောင်းကို လက်ရှိအချိန်နဲ့ sync လုပ်ရန်** ကို နှိပ်နိုင်ပါတယ်။
ဒီ animation က စာလုံးအလိုက် vocal alignment အတိအကျ မဟုတ်ပါ။

ကိုယ့် TXT/LRC ကို **Lyrics → Load lyrics** နဲ့ ထည့်နိုင်ပါတယ်။ LRC ကို သူ့ timestamps အတိုင်း
ပြပြီး TXT ကို estimated timing နဲ့ ပြပါတယ်။ Imported sheet နဲ့ sync points ကို user စက်မှာပဲ
သိမ်းလို့ နောက်တစ်ခါ offline ပြန်ဖွင့်နိုင်ပါတယ်။ **AI chords only** က ဆက်စပ်ထားတဲ့ sheet ကို
ဖယ်ပြီး AI chord သီးသန့် ပြန်ပြပါတယ်။ အသေးစိတ်က [အသုံးပြုနည်း](readme/07_how_to_use.md) မှာပါ။
အဟောင်း library မှာ practice files မရှိသေးရင် Sing selected ကနေ background မှာ ပြန်ပြင်ဆင်ပါတယ်။

## Local audio အသုံးပြုနည်း

1. **Local audio tools** tab ရဲ့ **Open song** နဲ့ MP3, WAV, FLAC, M4A စတဲ့ audio file ရွေးပါ။
2. **Export folder** ရွေးပါ။ Default က `~/Music/Rhythmokie` ပါ။
3. **Prepare song** ကိုနှိပ်ပါ။ Vocal/Rhythm playback modes နဲ့ AI chords ကို ပြင်ဆင်ပါတယ်။
4. **Vocal**, **Rhythm**, **Sing selected** controls တွေကို သုံးပါ။
5. **Open exports** နဲ့ ထွက်လာတဲ့ 24-bit WAV / JSON ဖိုင်တွေကို ဖွင့်နိုင်ပါတယ်။

## Processing နဲ့ ကန့်သတ်ချက်များ

- UI ကနေ သီးခြား worker process နဲ့ model ကို run ပါတယ်။ **Cancel** နဲ့ ရပ်နိုင်ပြီး
  window ပိတ်ရင် လက်ရှိ job ကို ရပ်ပါတယ်။ Linux/Windows မှာ FFmpeg child process ကိုပါ ရပ်ပါတယ်။
- Song content + model အလိုက် float WAV stems ကို Qt ရဲ့ application cache folder ထဲ သိမ်းပါတယ်။
  တူညီတဲ့ သီချင်းနဲ့ model အတွက် stem ပြန်ခွဲစရာ မလိုပါ။ Standard နဲ့ Fine-tuned model cache မတူပါ။
- `htdemucs` က default ပါ။ `htdemucs_ft` က model ensemble ဖြစ်လို့ ပိုနှေးပါတယ်။
- Guitar-role model weights ကို ပထမ processing အချိန် download လုပ်ပါတယ်။
  နောက်သီချင်းတွေမှာ ပြန် download မလုပ်ပါ။ CPU ပေါ်မှာ ပထမပြင်ဆင်ချိန် ပိုကြာနိုင်ပါတယ်။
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
  engine/practice.py   Vocal/Rhythm toggle modes and complete practice assets
  engine/guitar.py     Guitar extraction and lead/rhythm role model
  engine/lyrics.py     Optional user lyrics and TXT/LRC import
  engine/song_links.py StudioMaj7 chord/lyric sheet import
  engine/sheet_alignment.py Estimated sheet timing and manual sync points
  ui/song_sheet.py     Complete chord/lyrics window with synchronized playback
  ui/theme.py          Shared color profile 2, palette, controls and dialogs
```

Reference APIs: [Demucs](https://github.com/facebookresearch/demucs),
[Qt media player](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaPlayer.html),
[librosa](https://librosa.org/doc/latest/index.html).
