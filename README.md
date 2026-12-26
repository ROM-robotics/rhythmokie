# Rhythmokie

သီချင်းထဲက vocal နဲ့ instrument tracks ခွဲခြင်း၊ ဖွင့်/ပိတ် mix လုပ်ခြင်း၊ chord + lyrics
ကြည့်ဆိုခြင်းအတွက် Python / PySide6 desktop app ဖြစ်ပါတယ်။ UVR6 inference ကို local မှာ run ပါတယ်။
Model အသစ် train လုပ်ဖို့ မလိုပါ။ Audio ကို server ပေါ် upload မလုပ်ပါ။

Container image ကို [`docker build` guide](readme/01_how_to_build_docker_image.md) အတိုင်း
တည်ဆောက်ပါ။ Python modules၊ build tools နဲ့ AI model weights တွေကို image ထဲမှာ ကြိုထည့်ပါတယ်။
ပြီးရင် [`docker run` နဲ့ AppImage build နည်း](readme/02_how_to_build_appimage.md) ကို သုံးပါ။
Windows အတွက် [Windows portable build guide](readme/06_windows_build.md) ရှိပါတယ်။
Lyrics/chords user data ကို image ထဲမထည့်ဘဲ user စက်မှာပဲ သိမ်းပါတယ်။

## Ubuntu setup (Python 3.11–3.12)

FFmpeg လိုပါတယ်။ မရှိရင် အရင် install လုပ်ပါ။

```bash
sudo apt install ffmpeg curl software-properties-common
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.11 python3.11-venv
bash scripts/setup.sh
source .venv/bin/activate
rhythmokie
```

`setup.sh` က project ရဲ့ `.venv` ထဲမှာ CUDA 12.8 အထောက်အပံ့ပါတဲ့ PyTorch နဲ့ dependencies တွေ install လုပ်ပါတယ်။
UVR6 inference အတွက် Python 3.11+ နဲ့ PyTorch / Torchaudio 2.9.1 လိုပါတယ်။
Source setup မှာ ပထမ separation လုပ်ချိန် UVR model weights ~1.6 GB ကို download လုပ်ပါတယ်။
AppImage/Windows portable build ထဲမှာတော့ model weights ကြိုတင်ပါဝင်ပါတယ်။
NVIDIA GPU နဲ့ CUDA driver ရှိရင် Auto mode က GPU ကိုသုံးပြီး၊ မရှိရင် CPU ကို အလိုအလျောက်သုံးပါတယ်။

Manual setup:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python .rom_docker/install_torch.py --cache .cache/torch-cuda-wheels
python -m pip install -e '.[separation,dev]'
python -m rhythmokie
```

CUDA wheel က CPU ပေါ်မှာလည်း အလုပ်လုပ်ပါတယ်။ GPU မတွေ့ရင် Auto က CPU ကိုသုံးပေးပါတယ်။
GPU ကို အတင်းသုံးရန် `NVIDIA CUDA` ကိုရွေးနိုင်ပြီး NVIDIA driver လိုအပ်ပါတယ်။

## YouTube queue နဲ့ သိမ်းထားတဲ့ သီချင်းများ

1. App ဖွင့်ပြီး **YouTube queue & library** tab မှာ YouTube video link တွေကို
   **တစ်ကြောင်းတစ်ခု** paste လုပ်ပါ။ **Add to queue** ကိုနှိပ်ပါ။ Queue မရှိသေးရင်
   အလိုလျောက် စတင်ပြီး **Start / Resume** က pause ထားတာကို ပြန်ဆက်ဖို့ သုံးပါတယ်။
2. သီချင်းတွေကို တစ်ပုဒ်ချင်း audio download → UVR6 vocals/guitar/keys/synth/bass/drums/
   percussion/orchestra ခွဲ → chord/key/BPM ခန့်မှန်း → **Ready** အဖြစ် ဆက်တိုက် သိမ်းပါတယ်။
   Video ကို download/display မလုပ်ပါ။
3. Ready ဖြစ်တဲ့ သီချင်းကို ရွေးပြီး **ရွေးဆိုမယ် / Sing selected** နှိပ်ပါ
   (သို့မဟုတ် row ကို double-click လုပ်ပါ)။ သီချင်းတစ်ပုဒ်လုံးရဲ့ **chord + lyrics** ကို
   window အသစ်မှာ ပြပြီး instrumental အသံဖွင့်ပါတယ်။ လက်ရှိ chord နဲ့ lyric line ကို highlight လုပ်ပါတယ်။
4. Queue က နောက်သီချင်းကို ပြင်ဆင်နေချိန်မှာ ready ဖြစ်ပြီးသားပုဒ်ကို ရွေးဆိုနိုင်ပါတယ်။

Default library က **`~/Music/Rhythmokie/library`** ပါ။ **Choose folder** နဲ့ ပြောင်းနိုင်ပြီး
နောက် app ဖွင့်ရင် နောက်ဆုံးရွေးထားတဲ့ library ကို ပြန်ဖွင့်ပါတယ်။ သီချင်းတစ်ပုဒ်ရဲ့ downloaded
audio၊ AI output WAV များ၊ AI chords/notes JSON၊ lyrics နဲ့ sync points အားလုံးကို
`songs/<သီချင်းအမည်>/` folder တစ်ခုတည်းမှာ စုစည်းသိမ်းပါတယ်။
Ready ဖြစ်ပြီးသားပုဒ်တွေကို offline ပြန်ဖွင့်နိုင်ပါတယ်။ WAV/stem cache တွေအတွက် disk space လိုပါတယ်။
**Data backup** နဲ့ သိမ်းမယ့် folder/file ကို ရွေးပြီး သီချင်းအားလုံးကို ZIP တစ်ခုထဲ save
လုပ်နိုင်ပြီး **Restore backup** နဲ့ ZIP ထဲက သီချင်းအမည် folder တွေနဲ့ library ကို ပြန်ယူနိုင်ပါတယ်။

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
  ကို သုံးပါတယ်။ UVR6 အတွက် Python 3.11–3.12 လိုပါတယ်။

Library တစ်ခုကို app window တစ်ခုကပဲ queue run လုပ်နိုင်ပါတယ်။ Local audio **Prepare song** နဲ့
YouTube download/vocal separation တွေကို queue တစ်ခုတည်းမှာ တစ်ပုဒ်ချင်း ဆက်တိုက် run
လုပ်ပါတယ်။ Running ဖြစ်နေစဉ် local song အသစ်ထပ်ထည့်လျှင်လည်း queue ထဲ ဆက်တန်းစီပြီး
သီချင်းဆိုနေစဉ်မှာလည်း နောက်ခံ processing ဆက်လုပ်ပါတယ်။

## Track controls နဲ့ playback

- **UVR6 tracks** panel မှာ Vocal, Guitar, Keys/Piano, Synth, Bass, Drums, Percussion,
  Orchestra နဲ့ Other/Remainder တို့ကို playback လုပ်နေစဉ် တစ်ခုချင်း on/off လုပ်နိုင်ပါတယ်။
  အစမှာ Vocal ပိတ်ပြီး အခြား stem တွေဖွင့်ထားတဲ့ karaoke mix အဖြစ်စတင်ပါတယ်။
- **Model** မှာ Multi-track (UVR model 8 ခုလုံး) သို့မဟုတ် Vocals only (Vocal model တစ်ခုတည်း)
  ရွေးနိုင်ပါတယ်။ Vocals-only mode မှာ Instrumental stem ကို original အသံထဲက Vocal stem ကိုနုတ်ပြီး
  တွက်ပေးပါတယ်။ YouTube queue အတွက်လည်း ရွေးထားတဲ့ mode ကိုသုံးပါတယ်။
- **Vocal: On / Off** နဲ့ **Rhythm: On / Off** က older two-role practice mode တွေကို
  ထိန်းချုပ်ပါတယ်။ UVR6 multi-track သီချင်းအတွက် stem checkbox တွေကို သုံးပါ။
- **Sing selected** — သီချင်းတစ်ပုဒ်လုံးရဲ့ chord နဲ့ lyrics ကို window အသစ်မှာ ကြည့်ဆိုပါ။

Toggle ပြောင်းချိန် သီချင်းကို အစက ပြန်မဖွင့်ဘဲ လက်ရှိအချိန်ကနေ ဆက်ပါတယ်။
Window အသစ်ထဲမှာလည်း Vocal/Rhythm controls နဲ့ Play/Pause၊ **Stop** ပါပါတယ်။ Stop က
playback ကိုရပ်ပြီး အချိန်ကို အစပြန်ထားပါတယ်။ Space နဲ့ Play/Pause
လုပ်နိုင်ပြီး အချိန်ကိုနှိပ်ကာ seek လုပ်နိုင်ပါတယ်။

UVR6 က XLANCE MSR model တစ်ခုချင်းစီနဲ့ track ကို ခွဲထုတ်ပါတယ်။ `Other / Remainder` က
ခန့်မှန်းထားတဲ့ stems များကို original ထဲက နုတ်ထားတဲ့ ကျန်အသံဖြစ်ပြီး track အားလုံးဖွင့်ရင်
mix ကိုပြန်တည်ဆောက်နိုင်ပါတယ်။ AI separation က ခန့်မှန်းချက်ဖြစ်လို့ track အချင်းချင်း
တချို့အသံထပ်ပါနိုင်ပါတယ်။ Model/UVR code licenses နဲ့ attributions က output app ထဲမှာ ပါပါတယ်။

Main window ရဲ့ **မြန်မာ သီချင်း စာသား/chord ရှာရန်** က [StudioMaj7](https://studiomaj7.com)
ကိုလည်းကောင်း၊ **English သီချင်း စာသား/chord ရှာရန်** က [Chordie](https://www.chordie.com)
ကိုလည်းကောင်း browser မှာ ဖွင့်ပေးပါတယ်။ သီချင်းကို Sing selected နဲ့ဖွင့်ပြီး optional link field ထဲမှာ
`https://studiomaj7.com/songs/2156/` သို့မဟုတ် `https://www.chordie.com/source-songs/6721409/`
လို song URL ထည့်ကာ **Load chords / lyrics** နှိပ်ပါ။
Link ကို အောက်က **Chords / lyrics for** မှာပြထားတဲ့ လက်ရှိသီချင်းနဲ့ ဆက်စပ်သိမ်းပါတယ်။

Link မထည့်ထားရင် **lyrics မပါဘဲ AI chords ပဲပြပါတယ်**။ Link ထည့်ထားရင် မူရင်း lyrics/chords
နဲ့ AI ခန့်မှန်း chord timeline နှစ်မျိုးကို ခွဲပြပြီး လက်ရှိ chord တွေကို animate/highlight လုပ်ပါတယ်။
Lyrics စာမျက်နှာကို **fit size** နဲ့ အငြိမ်ပြထားပြီး scrolling မလုပ်ဘဲ တစ်ပုဒ်လုံး မြင်နိုင်ပါတယ်။
**Ctrl+wheel / pinch / zoom button** နဲ့ zoom ဆွဲမှသာ scroll လုပ်ပြီး ကြည့်နိုင်တဲ့ mode ထဲ ဝင်ပါတယ်။
**Fit / Ctrl+0** နဲ့ fit mode ပြန်ထားနိုင်ပါတယ်။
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
3. **Prepare song** ကိုနှိပ်ပါ။ Job က background queue ထဲ ဝင်ပြီး Vocal/Rhythm playback
   modes နဲ့ AI chords ကို ပြင်ဆင်ပါတယ်။ ပြီးချိန်မှာ **Vocal**, **Rhythm**, **Sing selected**
   controls တွေကို သုံးပါ။ Queue run နေစဉ်မှာ သီးခြား file ရွေးပြီး နောက်ထပ် job ထပ်တန်းစီနိုင်ပါတယ်။
4. Output တွေက **Export folder** အောက်က သီချင်းအမည် folder ထဲမှာ WAV/JSON/lyrics အတူ သိမ်းပါတယ်။
   **Open exports** နဲ့ အဲဒီ folder ကို ဖွင့်နိုင်ပါတယ်။

## Processing နဲ့ ကန့်သတ်ချက်များ

- UI ကနေ သီးခြား worker process နဲ့ model ကို run ပါတယ်။ **Cancel** နဲ့ ရပ်နိုင်ပြီး
  window ပိတ်ရင် လက်ရှိ job ကို ရပ်ပါတယ်။ Linux/Windows မှာ FFmpeg child process ကိုပါ ရပ်ပါတယ်။
- Song content + model အလိုက် float WAV stems ကို Qt ရဲ့ application cache folder ထဲ သိမ်းပါတယ်။
  တူညီတဲ့ သီချင်းနဲ့ model အတွက် stem ပြန်ခွဲစရာ မလိုပါ။ Standard နဲ့ Fine-tuned model cache မတူပါ။
- Multi-track mode က UVR6 XLANCE MSR model 8 ခုကို တစ်ပုဒ်အတွက် အစဉ်လိုက် run ပါတယ်။
  Vocals-only mode က Vocal model တစ်ခုတည်းကို run ပါတယ်။ Model တစ်ခုချင်း ~204 MB ဖြစ်ပြီး
  AppImage မှာ CUDA runtime ပါဝင်တာကြောင့် download အရွယ် ~5 GB ဖြစ်ပါတယ်။
- Official upstream code: [Ultimate Vocal Remover GUI](https://github.com/Anjok07/ultimatevocalremovergui)
  (MIT). Bundled XLANCE MSR weights ကို MIT license ပါတဲ့ catalog entries မှသာ ရွေးထားပါတယ်။
  အခြား catalog models တွေမှာ non-commercial သို့မဟုတ် မဖော်ပြထားတဲ့ license ရှိနိုင်ပါတယ်။
- Vocals/reverb/percussion တွေ 100% လုံးဝပျောက်မယ်လို့ အာမမခံနိုင်ပါ။
- Chords က chroma template matching နဲ့ ခန့်မှန်းထားတဲ့ **major/minor triads** ပဲ ဖြစ်ပါတယ်။
  Seventh, suspended, diminished စတဲ့ chords တွေအတွက် dedicated chord model လိုပါတယ်။
  `N` က ရှင်းလင်းတဲ့ chord မတွေ့တာပါ။ Template match score က မှန်ကန်နိုင်ခြေ probability မဟုတ်ပါ။
  Key နဲ့ BPM လည်း ခန့်မှန်းချက်ပါ။ Tempo half/double ဖြစ်နိုင်ပါတယ်။
- Analysis က vocals နဲ့ guitar estimate ကိုနုတ်ထားတဲ့ backing mix ကို သုံးပါတယ်။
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
  engine/uvr_separation.py  UVR6 model loading and instrument stems
  engine/youtube.py    Audio-only YouTube downloader
  engine/prepare.py    Download → instrumental + chords → ready library item
  engine/practice.py   Vocal/Rhythm toggle modes and complete practice assets
  engine/guitar.py     Guitar extraction and lead/rhythm role model
  resources/uvr_models.json  Pinned model URLs, licenses and SHA-256 hashes
  engine/lyrics.py     Optional user lyrics and TXT/LRC import
  engine/song_links.py StudioMaj7/Chordie chord/lyric sheet import
  engine/sheet_alignment.py Estimated sheet timing and manual sync points
  ui/song_sheet.py     Complete chord/lyrics window with synchronized playback
  ui/theme.py          Shared color profile 2, palette, controls and dialogs
```

Reference APIs: [Demucs](https://github.com/facebookresearch/demucs),
[Qt media player](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaPlayer.html),
[librosa](https://librosa.org/doc/latest/index.html).
