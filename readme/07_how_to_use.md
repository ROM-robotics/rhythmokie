# Rhythmokie အသုံးပြုနည်း

Linux အတွက် [Docker image build](01_how_to_build_docker_image.md) နဲ့
[AppImage build](02_how_to_build_appimage.md) ကို အဆင့်လိုက်လုပ်ပါ။
Windows portable ZIP အတွက် [Windows build guide](06_windows_build.md) ကို ကြည့်ပါ။

## App ဖွင့်ခြင်း

Linux မှာ—

```bash
chmod +x build/Rhythmokie-x86_64.AppImage
./build/Rhythmokie-x86_64.AppImage
```

FUSE မရှိရင် `APPIMAGE_EXTRACT_AND_RUN=1 ./build/Rhythmokie-x86_64.AppImage` သုံးပါ။
Windows မှာ ZIP ကို folder တစ်ခုထဲ အပြည့် extract လုပ်ပြီး `Rhythmokie.exe` ဖွင့်ပါ။
`_internal` folder ကို executable နဲ့အတူထားပါ။

## သီချင်းထည့်ခြင်းနဲ့ ရွေးဆိုခြင်း

1. YouTube queue & library tab မှာ YouTube song links တွေကို တစ်ကြောင်းတစ်ခု ထည့်ပါ။
2. **Add to queue** နှိပ်ပါ။ Queue မရှိသေးရင် အလိုလျောက်စပြီး တစ်ပုဒ်ပြီးမှ နောက်တစ်ပုဒ်
   process လုပ်ပါတယ်။ **Pause after current** နဲ့ ရပ်နိုင်ပြီး **Start / Resume** နဲ့ ပြန်ဆက်နိုင်ပါတယ်။
3. Ready ဖြစ်တဲ့သီချင်းကို ရွေးပြီး Sing selected နှိပ်ပါ။ သီချင်းတစ်ပုဒ်လုံးရဲ့ chord window
   ဖွင့်ပေးပြီး playback စပါတယ်။ Queue က နောက်သီချင်းကို ဆက်လုပ်နိုင်ပါတယ်။
4. Local audio သုံးချင်ရင် Local audio tools → Open song → Prepare song လုပ်ပါ။ Local job
   တွေလည်း queue တစ်ခုတည်းထဲ ဝင်ပြီး download/separation တွေနဲ့ တစ်ပုဒ်ချင်း ဆက်တိုက် run ပါတယ်။

UVR6 ပြင်ဆင်ပြီးသော သီချင်းမှာ **UVR6 tracks** panel ထဲက Vocal, Guitar, Keys/Piano,
Synth, Bass, Drums, Percussion, Orchestra နဲ့ Other/Remainder ကို playback လုပ်နေစဉ်
တစ်ခုချင်း on/off လုပ်နိုင်ပါတယ်။ Default က karaoke အတွက် vocals ပိတ်ပြီး အခြား tracks ဖွင့်ထားခြင်းပါ။
Other/Remainder က ခန့်မှန်းခွဲထားတဲ့ stem အားလုံးကို original audio ထဲက နုတ်ထားတဲ့ ကျန်အသံဖြစ်ပါတယ်။
AI ခန့်မှန်းချက်ဖြစ်လို့ track အချင်းချင်း အသံထပ်ပါနိုင်ပါတယ်။

**Play/Pause** နဲ့ ခဏရပ်/ဆက်ဖွင့်နိုင်ပြီး **Stop** က သီချင်းကိုရပ်ကာ အစအချိန် ပြန်ထားပါတယ်။
Main window နဲ့ chord/lyrics window နှစ်ခုစလုံးမှာ Stop ပါပါတယ်။ Stop နှိပ်ခြင်းက queue processing
ကို မရပ်ပါ။ Queue အတွက် Cancel current / Pause after current controls ကို သုံးပါ။

## Lyrics နဲ့ မူရင်း chords link ထည့်ခြင်း

1. Main window ရဲ့ **မြန်မာ သီချင်း စာသား/chord ရှာရန်** button က `https://studiomaj7.com`
   ကိုလည်းကောင်း၊ **English သီချင်း စာသား/chord ရှာရန်** button က
   `https://www.chordie.com` ကိုလည်းကောင်း browser မှာဖွင့်ပေးပါတယ်။ သက်ဆိုင်ရာသီချင်းကို ရှာပါ။
2. App မှာ သက်ဆိုင်တဲ့ ready သီချင်းကို Sing selected နဲ့ဖွင့်ပါ။ Link field အောက်က
   **Chords / lyrics for: သီချင်းအမည်** ကို စစ်ပါ။ Library row ရွေးရုံနဲ့ လက်ရှိသီချင်း မပြောင်းပါ။
3. `https://studiomaj7.com/songs/2156/` သို့မဟုတ် `https://www.chordie.com/source-songs/6721409/`
   လို song URL ကို optional link field ထဲ ထည့်ပြီး **Load chords / lyrics** နှိပ်ပါ။
   Import က background မှာ လုပ်တာမို့ playback ဆက်သုံးနိုင်ပါတယ်။
4. Chord/lyrics window မှာ မူရင်းစာသားနဲ့ မူရင်း chord တွေ၊ AI chord timeline ကို သီးခြားမြင်ရပါမယ်။
   မူရင်း chord ကို စာသားနဲ့ တွဲပြထားပြီး လက်ရှိ AI chord / sheet chord နှစ်ခုစလုံး animate လုပ်ပါတယ်။
   Web URL ကနေ ထည့်ထားတဲ့ lyrics ကို **fit size** နဲ့ အငြိမ်ပြထားပြီး scrolling မလုပ်ဘဲ
   တစ်ပုဒ်လုံး ကြည့်နိုင်ပါတယ်။ **Ctrl+wheel / pinch / + button** နဲ့ zoom ဆွဲမှ scroll လုပ်နိုင်တဲ့
   mode ထဲ ဝင်ပါတယ်။ **Fit / Ctrl+0** နဲ့ fit mode ပြန်ထားနိုင်ပါတယ်။

Link မထည့်ထားရင် lyrics မပြပါ။ AI ခန့်မှန်း chord timeline ပဲပြပါတယ်။ Fake/demo စာသား မသုံးတော့ပါ။
သိမ်းပြီးသား link ကို ဖယ်ချင်ရင် **AI chords only** ကို နှိပ်ပါ။ နောက်ဖွင့်ချိန်မှာလည်း ဖယ်ထားတာကို မှတ်မိပါတယ်။
Import မအောင်မြင်ရင် အရင်သိမ်းထားတဲ့ sheet ကို ဆက်ထိန်းထားပြီး error ကို main status မှာပြပါတယ်။

## Animation timing ချိန်ခြင်း

StudioMaj7 နဲ့ Chordie sheet တွေမှာ သီချင်း playback timestamps မပါပါ။ Source chords ရဲ့ အစဉ်ကို AI chord
အစဉ်နဲ့ တွဲပြီး timing ခန့်မှန်းပါတယ်။ ဒါကြောင့် **Sheet timing: ခန့်မှန်းထားပါတယ်** လို့ ပြထားပါတယ်။
တခြား recording၊ instrumental intro၊ section အထပ်၊ repeat signs တွေကြောင့် timing ကွာနိုင်ပါတယ်။

စာကြောင်းတစ်ကြောင်းရဲ့အချိန်ကို ချိန်ဖို့—

1. အပေါ်က line dropdown မှာ သက်ဆိုင်ရာစာကြောင်းကို ရွေးပါ။
2. သီချင်းကို အဲဒီစာကြောင်းစမယ့်နေရာအထိ ဖွင့်/seek လုပ်ပြီး pause ချပါ။
3. **ဒီစာကြောင်းကို လက်ရှိအချိန်နဲ့ sync လုပ်ရန်** နှိပ်ပါ။
4. လိုတဲ့ စာကြောင်းတွေကို ဆက်ချိန်နိုင်ပါတယ်။ စာကြောင်းအစဉ်နဲ့ အချိန်အစဉ် တိုးရပါမယ်။

Sync ချထားတဲ့အချိန်တွေကြားမှာ ခန့်မှန်းဖြည့်ပါတယ်။ Vocal စာလုံးတစ်လုံးချင်းကို အတိအကျ
ခွဲခြားထားခြင်း မဟုတ်ပါ။ မူရင်း sheet chord နဲ့ AI chord က သီးခြားဒေတာဖြစ်လို့ မတူနိုင်ပါတယ်။
Follow playback ကို ပိတ်ထားရင် အလိုအလျောက် scroll မလုပ်တော့လို့ စာသားတစ်ပုဒ်လုံး လွတ်လပ်စွာကြည့်နိုင်ပါတယ်။
Timestamp/chord ကိုနှိပ်ပြီး seek လုပ်နိုင်သလို Space နဲ့ Play/Pause လုပ်နိုင်ပါတယ်။
ကိုယ့် TXT/LRC ရှိရင် Lyrics → Load lyrics နဲ့ ထည့်နိုင်ပါတယ်။ LRC မှာပါပြီးသား timestamps ကို သုံးပါတယ်။

## User data သိမ်းထားတဲ့နေရာ

Default library က user ရဲ့ `Music/Rhythmokie/library` ပါ။ Choose folder နဲ့ ပြောင်းနိုင်ပါတယ်။
YouTube သီချင်းတစ်ပုဒ်အတွက် download လုပ်ထားတဲ့ audio၊ AI output များ၊ AI chords/notes၊
lyrics နဲ့ sync points အားလုံးကို **သီချင်းအမည်နဲ့ folder** တစ်ခုတည်းမှာ စုစည်းသိမ်းပါတယ်။
အမည်တူ နှစ်ပုဒ်ရှိရင် နောက်ပိုင်းအပုဒ်ကို `သီချင်းအမည် (2)` လို ခွဲပေးပါတယ်။
အဟောင်း library ထဲက `songs/<youtube-id>/` folder တွေကိုလည်း ဆက်ဖတ်နိုင်ပါတယ်။

```text
library/
  library.sqlite3
  songs/<သီချင်းအမည်>/
    source.<audio-format>  Original downloaded audio
    vocal_*_rhythm_*.wav   AI output playback tracks
    stem_*.wav             UVR6-separated vocal/instrument tracks
    chords.json            AI-generated chords/key/BPM notes
    lyrics.json            Empty lyrics metadata when no link was supplied
    practice.json
    user_lyrics.json       Imported web lyrics, original chords, sync points,
                           and manually loaded TXT/LRC lyrics
  .stems/
```

Local audio ကို Prepare song လုပ်ရင် **Export folder** အောက်မှာ သီချင်းအမည် folder တစ်ခုဆောက်ပြီး
WAV output၊ `chords.json`၊ `lyrics.json`၊ `practice.json` နဲ့ `user_lyrics.json` တို့ကို
အတူသိမ်းပါတယ်။ Restart ချိန်မှာ ပြန်ရှာနိုင်ဖို့ sheet ကို user app-data directory ရဲ့
`song-sheets/<သီချင်းအမည်>/` ထဲမှာလည်း ထပ်သိမ်းထားပါတယ်။ Link field အောက်က
**Chords / lyrics for** စာသားပေါ် pointer တင်ရင် သိမ်းမယ့် JSON path ကို tooltip မှာ တွေ့နိုင်ပါတယ်။

### Data backup နဲ့ Restore

- **YouTube queue & library** tab က **Data backup** ကို နှိပ်ပါ။ Zip file နာမည်နဲ့ သိမ်းမယ့်
  folder ကို ရွေးပြီး save လုပ်ပါ။ Library database နဲ့ သီချင်းအမည် folder တွေထဲက
  audio/MP3၊ AI output WAV များ၊ lyrics၊ original chords၊ AI chords/notes နဲ့ sync points
  အားလုံး `.zip` တစ်ခုတည်းထဲ ပါသွားပါတယ်။
- **Restore backup** ကို နှိပ်ပြီး သိမ်းထားတဲ့ `.zip` ကို ရွေးပါ။ သီချင်းအမည် folder တွေနဲ့
  library စာရင်းကို ပြန်လည်ရယူပြီး Ready ဖြစ်ပြီးသားသီချင်းတွေကို offline ဆက်ဆိုနိုင်ပါတယ်။
  သီချင်းအမည်တူ folder ရှိပြီးသားဆိုရင် `(2)`, `(3)` စသဖြင့် မထပ်အောင် ခွဲပေးပါတယ်။
- Backup/Restore မလုပ်ခင် queue processing ပြီးဆုံးအောင် (သို့မဟုတ် pause/cancel လုပ်ပြီး)
  စောင့်ပါ။ Backup `.zip` ကို တခြားစက် သို့မဟုတ် USB drive သို့ ကူးယူသိမ်းထားနိုင်ပါတယ်။

## UVR6 AI models နဲ့ build

- Official [Ultimate Vocal Remover GUI source](https://github.com/Anjok07/ultimatevocalremovergui)
  ရဲ့ headless inference ကို app ထဲ ပေါင်းစပ်ထားပါတယ် (UVR6 code, MIT license)။
- Bundled XLANCE MSR weights က UVR catalog မှာ MIT license ထုတ်ဖော်ထားတဲ့ 8 models ဖြစ်ပါတယ်။
  အမည်နဲ့ license detail ကို `readme/05_ai_models.md` မှာ ကြည့်ပါ။
- Studio ရဲ့ **Model** selector မှာ 8-stem Multi-track နဲ့ Vocals-only ကိုရွေးနိုင်ပါတယ်။
  Vocals-only က Vocal model တစ်ခုတည်း run ပြီး ကျန်အသံကို `Instrumental` အဖြစ်တွက်ပေးပါတယ်။
- AppImage/Windows portable မှာ အဲဒီ weights ပါဝင်တာကြောင့် offline separation ရနိုင်ပြီး
  model ထပ်ဒေါင်းလုဒ်လုပ်စရာမလိုပါ။ Linux AppImage မှာ CUDA runtime ပါလို့ download အရွယ် ~5 GB
  ဖြစ်ပါတယ်။ Source setup မှာ ပထမခွဲချိန် model cache ကို download လုပ်ပါတယ်။
- Builder ကို ပြန်တည်ဆောက်ရန် repository root မှာ—

  ```bash
  docker build --network host --file .rom_docker/Dockerfile \
    --tag romrobotics/rhythmokie_builder:22.04 .
  ```

Lyrics၊ original chords၊ AI chord data၊ sync points နဲ့ song library တွေကို user computer မှာပဲ
သိမ်းပါတယ်။ Container image၊ Windows ZIP နဲ့ repository ထဲ ထည့်သွင်းဖြန့်ဝေခြင်း မလုပ်ပါ။
Imported sheet ရှိပြီးသားဆိုရင် နောက်တစ်ခါ ဖွင့်ဖို့ website ကို ပြန်ဆက်သွယ်စရာ မလိုပါ။
YouTube song အသစ် download နဲ့ sheet link အသစ် import လုပ်ချိန်မှာ internet လိုပါတယ်။
