# Rhythmokie အသုံးပြုနည်း

## App ဖွင့်ခြင်း

Build ထုတ်ထားတဲ့ Linux x86_64 AppImage ကို desktop terminal ကနေ ဖွင့်ပါ။

```bash
chmod +x build/Rhythmokie-x86_64.AppImage
./build/Rhythmokie-x86_64.AppImage
```

FUSE မရှိလို့ mount error တက်ရင် extract-and-run mode နဲ့ ဖွင့်နိုင်ပါတယ်။

```bash
APPIMAGE_EXTRACT_AND_RUN=1 ./build/Rhythmokie-x86_64.AppImage
```

Portable directory build ကို သုံးရင်—

```bash
./build/portable/rhythmokie/rhythmokie
```

`_internal/` folder ပါတဲ့ `build/portable/rhythmokie/` folder တစ်ခုလုံးကို အတူထားပါ။
AppImage/portable build မှာ Python၊ CPU AI engine နဲ့ FFmpeg ပါပြီးသား ဖြစ်ပါတယ်။
Model weights ကို ပထမ processing အချိန်မှ internet နဲ့ download လုပ်ပါမယ်။
Build ထုတ်နည်းက [01_how_to_build_docker_image.md](01_how_to_build_docker_image.md) မှာပါ။

Source code ကနေ run ချင်ရင်—

```bash
sudo apt install ffmpeg
bash scripts/setup.sh
.venv/bin/rhythmokie
```

## YouTube links အများကြီးနဲ့ စတင်ခြင်း

1. **YouTube queue & library** tab မှာ သီချင်း video link တွေကို **တစ်ကြောင်းတစ်ခု** paste လုပ်ပါ။
2. အပေါ်က **Model** နဲ့ **Device** ကို ရွေးပါ။ CPU build အတွက် **Auto** သို့မဟုတ် **CPU** သုံးပါ။
3. **Add to queue** ကိုနှိပ်ပါ။ တူညီတဲ့ video link တွေကို ထပ်မထည့်ပါ။
4. **Start / Resume** ကိုနှိပ်ပါ။ တစ်ပုဒ်ချင်း audio download → vocal ဖျောက် →
   chords/key/BPM ခွဲ → **Ready** အဖြစ် သိမ်းပါတယ်။
5. Ready သီချင်းတစ်ပုဒ်ကို ရွေးပြီး **ရွေးဆိုမယ် / Sing selected** နှိပ်ပါ
   (သို့မဟုတ် row ကို double-click လုပ်ပါ)။

Video မပြဘဲ instrumental အသံနဲ့ chord ပဲ ပြပါတယ်။ လက်ရှိ chord ကို စာလုံးကြီးနဲ့ ပြပြီး
သီချင်းသွားတာနဲ့အမျှ chord table မှာ row ကို highlight လုပ်ပါတယ်။ Chord row ကို
double-click လုပ်ပြီး အဲဒီအချိန်ကို seek လုပ်နိုင်ပါတယ်။ Play/Pause၊ seek bar နဲ့ volume ပါပါတယ်။
Queue က နောက်ပုဒ်ကို လုပ်နေချိန်မှာလည်း ready ဖြစ်ပြီးသားပုဒ်ကို ရွေးဆိုနိုင်ပါတယ်။

## Queue ထိန်းချုပ်ခြင်း

| Button / Status | လုပ်ဆောင်ချက် |
| --- | --- |
| Add to queue | Paste လုပ်ထားတဲ့ link စာရင်းကို သိမ်းခြင်း |
| Start / Resume | Queued သီချင်းတွေကို တစ်ပုဒ်ချင်း စတင်ခြင်း |
| Pause after current | လက်ရှိပုဒ်ပြီးမှ ရပ်ခြင်း |
| Cancel current | လက်ရှိပုဒ်ကို ရပ်ခြင်း၊ queue run နေရင် နောက်ပုဒ် ဆက်လုပ်ခြင်း |
| Skip queued | ရွေးထားတဲ့ pending သီချင်းကို skip လုပ်ခြင်း |
| Retry selected | Failed/Cancelled သီချင်းကို လက်ရှိ Model/Device နဲ့ ပြန် queue ထည့်ခြင်း |
| Ready | သိမ်းပြီးသားဖြစ်လို့ ရွေးဆိုနိုင်ခြင်း |
| Failed | Network/processing error ဖြစ်ခြင်း၊ Details မှာ အကြောင်းရင်းကြည့်နိုင်ခြင်း |

App ပိတ်ရင် လက်ရှိ job ကို cancel လုပ်ပြီး စာရင်းကို သိမ်းပါတယ်။ ပြန်ဖွင့်တဲ့အခါ Cancelled ပုဒ်ကို
Retry လုပ်နိုင်ပြီး queued ပုဒ်တွေကို **Start / Resume** နဲ့ ဆက်လုပ်နိုင်ပါတယ်။ Crash ဖြစ်တဲ့
unfinished jobs ကို ပြန်ဖွင့်ချိန် Queued အဖြစ် ပြန်ထားပါတယ်။

## သိမ်းထားတဲ့ သီချင်းတွေ ဘယ်မှာရှိလဲ

Default library က **`~/Music/Rhythmokie/library`** ပါ။ **Choose folder** နဲ့ disk/folder
တစ်ခု ရွေးနိုင်ပြီး နောက် app ဖွင့်ချိန်မှာ နောက်ဆုံးရွေးထားတဲ့ library ကို ပြန်သုံးပါတယ်။

```text
library/
  library.sqlite3            Song list နဲ့ queue status
  songs/<youtube-video-id>/
    source.<audio-format>    Download လုပ်ထားတဲ့ original audio
    source-analyze-<id>/
      instrumental.wav       Vocal ဖျောက်ပြီးသား backing track
      chords.json            Chord timeline, key နဲ့ BPM
  .stems/                    ပြန်သုံးနိုင်တဲ့ separated stem cache
```

**Open folder** နဲ့ library ကိုဖွင့်နိုင်ပြီး **Open exports** နဲ့ လက်ရှိရွေးထားတဲ့ပုဒ်ရဲ့
instrumental/chord files ရှိတဲ့ folder ကို ဖွင့်နိုင်ပါတယ်။ Ready သီချင်းတွေကို offline ရွေးဆိုနိုင်ပါတယ်။
Library ကို ရွှေ့ချင်ရင် app ပိတ်ပြီး folder တစ်ခုလုံး ရွှေ့ကာ **Choose folder** နဲ့ ပြန်ရွေးပါ။

## Local audio ဖိုင်သုံးခြင်း

**Local audio tools** tab မှာ **Open song** နဲ့ MP3/WAV/FLAC/M4A စတဲ့ audio ကို ရွေးပါ။
Export folder ရွေးပြီး **Remove vocal**, **Extract rhythm**, **Chords · Key · BPM**,
**Remove rhythm** တစ်ခုကို နှိပ်ပါ။ Rhythm ဆိုတာ ဒီဗားရှင်းမှာ drums + bass ဖြစ်ပါတယ်။

YouTube queue နဲ့ local AI processing ကို တစ်ပြိုင်နက်မလုပ်အောင် ထိန်းထားပါတယ်။
Ready audio playback ကိုတော့ processing လုပ်နေချိန်မှာလည်း သုံးနိုင်ပါတယ်။

## ရလဒ်နဲ့ error များ

- Chords/key/BPM တွေက ခန့်မှန်းချက်တွေပါ။ Major/minor triads ပဲ ခွဲပြီး `N` က no clear chord ပါ။
- Vocal/reverb တွေ 100% ပျောက်မယ်လို့ မဆိုလိုပါ။ သီချင်းတစ်ပုဒ်ချင်း အရည်အသွေး ကွာနိုင်ပါတယ်။
- Link တစ်ကြောင်းက video တစ်ပုဒ်အတွက်ပါ။ Playlist-only links၊ live/upcoming streams နဲ့
  30 မိနစ်ထက်ရှည်တဲ့ video တွေကို လက်မခံပါ။
- Private/unavailable video သို့မဟုတ် network error ဖြစ်ရင် Failed မှာ details ပြပါတယ်။
- CPU build မှာ NVIDIA CUDA ကို ရွေးမိရင် Auto/CPU ပြောင်းပြီး failed song ကို Retry လုပ်ပါ။
- Build output က application files ပါ။ သီချင်း library ကို `build/` ထဲ မထားဘဲ ပုံမှန် Music
  folder သို့မဟုတ် ကိုယ်ရွေးထားတဲ့ library folder ထဲမှာ ထားပါ။
