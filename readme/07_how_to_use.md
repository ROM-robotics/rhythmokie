# Rhythmokie အသုံးပြုနည်း

Linux အတွက် [Docker image build](01_how_to_build_docker_image.md) နဲ့
[AppImage build](02_how_to_build_appimage.md) ကို အဆင့်လိုက်လုပ်ပါ။
Windows portable ZIP အတွက် [Windows build guide](06_windows_build.md) ကို ကြည့်ပါ။
GPU Support Pack download/verify နဲ့ build လုပ်နည်းကို
[Support tab & GPU Support Pack](10_support_gpu_pack.md) မှာ ကြည့်ပါ။

## App ဖွင့်ခြင်း

Linux မှာ—

```bash
chmod +x build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage
./build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage
```

FUSE မရှိရင် `APPIMAGE_EXTRACT_AND_RUN=1 ./build/Rhythmokie-Ubuntu-22.04-<tag>-x86_64.AppImage` သုံးပါ။
Ubuntu 26.04 builder နဲ့ build ရင် file အမည်က `Rhythmokie-Ubuntu-26.04-<tag>-x86_64.AppImage` ဖြစ်ပါတယ်။
`<tag>` က လက်ရှိ git tag သို့မဟုတ် အနီးစပ်ဆုံး tag ဖြစ်ပါတယ်။
Windows မှာ ZIP ကို folder တစ်ခုထဲ အပြည့် extract လုပ်ပြီး `Rhythmokie/Rhythmokie-<tag>.exe` ဖွင့်ပါ။
`_internal` folder ကို executable နဲ့အတူထားပါ။

## သီချင်းထည့်ခြင်းနဲ့ ရွေးဆိုခြင်း

1. YouTube queue & library tab မှာ YouTube song links တွေကို တစ်ကြောင်းတစ်ခု ထည့်ပါ။
2. **Add to queue** နှိပ်ပါ။ Queue မရှိသေးရင် အလိုလျောက်စပြီး တစ်ပုဒ်ပြီးမှ နောက်တစ်ပုဒ်
   process လုပ်ပါတယ်။ **Pause after current** နဲ့ ရပ်နိုင်ပြီး **Start / Resume** နဲ့ ပြန်ဆက်နိုင်ပါတယ်။
3. Ready ဖြစ်တဲ့သီချင်းကို ရွေးပြီး Sing selected နှိပ်ပါ။ သီချင်းတစ်ပုဒ်လုံးရဲ့ chord window
   ဖွင့်ပေးပြီး playback စပါတယ်။ Queue က နောက်သီချင်းကို ဆက်လုပ်နိုင်ပါတယ်။
   Table row ကို **touch/click ၁ ချက်** နှိပ်ရင် ready သီချင်း play ဖြစ်ပြီး
   **touch/click ၃ ချက်** နှိပ်ရင် queue/table ထဲကနေ remove (library folder ပါဖျက်) လုပ်ပါတယ်။
   လက်ရှိ process လုပ်နေတဲ့ သီချင်းကို Cancel current မလုပ်ဘဲ remove မလုပ်နိုင်ပါဘူး။
4. Local audio သုံးချင်ရင် Local audio tools → Open song → Prepare song လုပ်ပါ။ Local job
   တွေလည်း queue တစ်ခုတည်းထဲ ဝင်ပြီး download/separation တွေနဲ့ တစ်ပုဒ်ချင်း ဆက်တိုက် run ပါတယ်။

**Spleeter 2stems (default)** ပြင်ဆင်ပြီးသော သီချင်းမှာ **Vocals** နဲ့ **Instrumental** ကို
playback လုပ်နေစဉ် on/off လုပ်နိုင်ပါတယ်။ Default က karaoke အတွက် vocals ပိတ်ပြီး
instrumental ဖွင့်ထားခြင်းပါ။ Instrumental က original audio ထဲက vocal ကို နုတ်ထားတဲ့
ကျန်အသံဖြစ်ပါတယ်။ **XLANCE MSR (NVIDIA GPU)** ရွေးထားရင်တော့ Vocal, Guitar, Keys/Piano,
Synth, Bass, Drums, Percussion, Orchestra နဲ့ Other/Remainder ကို တစ်ခုချင်း on/off
လုပ်နိုင်ပါတယ်။ AI ခန့်မှန်းချက်ဖြစ်လို့ track အချင်းချင်း အသံထပ်ပါနိုင်ပါတယ်။

**Play/Pause** နဲ့ ခဏရပ်/ဆက်ဖွင့်နိုင်ပြီး **Stop** က သီချင်းကိုရပ်ကာ အစအချိန် ပြန်ထားပါတယ်။
Main window နဲ့ chord/lyrics window နှစ်ခုစလုံးမှာ Stop ပါပါတယ်။ Stop နှိပ်ခြင်းက queue processing
ကို မရပ်ပါ။ Queue အတွက် Cancel current / Pause after current controls ကို သုံးပါ။
Download၊ vocal separation၊ mode render နဲ့ chord analysis တစ်ခုချင်းစီရဲ့ လက်ရှိ
**processing percentage** ကို progress bar နဲ့ status မှာ ဂဏန်းအတိအကျပြပါတယ်။ သီချင်းဖွင့်/play
လုပ်ချိန်မှာ သေးငယ်တဲ့ **equalizer visualizer** ကို main window နဲ့ chord/lyrics window နှစ်ခုစလုံးမှာ
မြင်ရပြီး playback ရပ်ထားချိန်မှာ ငြိမ်နေပါတယ်။

## Audio Output tab နဲ့ Headphone + Speaker တစ်ပြိုင်တည်း

1. **Audio Output** tab မှာ **Output 1** ကို primary device ရွေးပါ။
2. **Output 2** ကို အခြား device (ဥပမာ speaker သို့မဟုတ် headphone) ရွေးပါ။
   Default က `Off (single output)` ဖြစ်ပါတယ်။
3. Output 1 နဲ့ Output 2 အတွက် Volume ကို သီးခြားချိန်ပြီး **Master volume** ကို
   output အားလုံးအတွက် သုံးပါ။
4. Output တစ်ခုချင်းစီရဲ့ ညာဘက်က **L / R speaker icon buttons** ကို နှိပ်ရင်
   သက်ဆိုင်ရာ device ရဲ့ left သို့မဟုတ် right channel မှာ beep အသံတိုလေး ထွက်ပါတယ်။
   Beep မထွက်ရင် device selector မှာ speaker/headphone output ကို ရွေးထားခြင်း၊
   Output Volume နဲ့ Master volume မသုညဖြစ်ခြင်းကို စစ်ပါ။ Output 2 ကို
   `Off (single output)` ထားချိန်မှာ Output 2 beep buttons တွေ disable ဖြစ်နေပါတယ်။
5. ရွေးထားတဲ့ device နဲ့ volume တွေကို app မှတ်ထားပြီး device hot-plug ဖြစ်ရင်
   list ကို refresh လုပ်ပါတယ်။
5. Headphone နဲ့ speaker ကို room တစ်ခုတည်းမှာ တစ်ပြိုင်တည်းဖွင့်ရင် acoustic echo
   ဖြစ်နိုင်ပါတယ်။ Bluetooth device latency ကို လက်ရှိ version မှာ manual delay trim
   မပေးရသေးပါ။ အသေးစိတ်ကို
   [Audio output & mixer plan](09_audio_output_and_mixer_plan.md) မှာ ကြည့်ပါ။
6. Tabs အစဉ်က `YouTube queue & library`, `Local audio tools`, `Audio Output`,
   `WiFi Stream`, `Support`, `About` ဖြစ်ပါတယ်။ **YouTube queue & library** နဲ့
   **Local audio tools** tab များမှာ playback · lyrics · practice controls များ ပါဝင်ပြီး
   Audio Output/WiFi Stream/Support/About tab များမှာ သက်ဆိုင်ရာ content ကိုသာ
   ပြထားပါတယ်။

## WiFi Stream နဲ့ Android client

1. Main window ရဲ့ **WiFi Stream** tab ကို ဖွင့်ပါ။ App စဖွင့်ကတည်းက stream က **default ON**
   ဖြစ်နေပြီး tab ထဲက checkbox နဲ့ OFF/ON လုပ်နိုင်ပါတယ်။
2. Tab မှာ တွေ့ရမယ့် **IP address, port, protocol (HTTP + SSE (JSON))** နဲ့
   QR ကို Rhythmokie Android client က scan ဖတ်ပြီး အလိုလျောက် ချိတ်ဆက်နိုင်ပါတယ်။
   QR က `http://<ip>:<port>/connect?protocol=http-sse` ဖြစ်ပြီး default port က `8765` ပါ။
   လိုအပ်ရင် port ကို ပြောင်းနိုင်ပါတယ်။
3. Android client က `/events` (Server-Sent Events, `event: state`, JSON) ကို subscribe လုပ်ပြီး
   သို့မဟုတ် `/state` ကို poll လုပ်ပြီး song title၊ playing/time၊ လက်ရှိ lyric line နဲ့ chord၊
   AI chord timeline၊ sheet chord/lyric events နဲ့ Vocal/Rhythm mix state တွေကို ရယူနိုင်ပါတယ်။
   `/connect` က endpoint/protocol manifest ကို ပြန်ပေးပါတယ်။
4. Computer နဲ့ Android ဖုန်းက တူညီတဲ့ WiFi/LAN ပေါ်မှာ ရှိရပါမယ်။ Firewall ရှိရင် TCP port
   `8765` (သို့မဟုတ် ပြောင်းထားတဲ့ port) ကို local network အတွက် ဖွင့်ပါ။ Stream က
   lyrics/chords/playback state ကိုသာ ပို့ပြီး audio ကို မပို့ပါ။ Off လုပ်ထားရင် server ကို
   ချက်ချင်းရပ်ပါတယ်။

**About** tab မှာ `R O M  D Y N A M I C S  Co.,Ltd` မှ ဖန်တီးထားကြောင်း၊ CPU default
Spleeter 2stems model၊ optional NVIDIA CUDA XLANCE MSR GPU models၊ WiFi stream၊
dual audio output နဲ့ နောင်ကျရန် special hardware mixer/recording architecture တွေကို
ဖတ်နိုင်ပါတယ်။

## Support tab နဲ့ GPU Support Pack

1. **Support** tab ကို ဖွင့်ပါ။ Tab ထဲမှာ `Target: <OS> · GPU ready/not ready` status နဲ့
   **Download GPU Support Pack** button ကို တွေ့ရပါမယ်။ Status က runtime မှာ တွက်တာပါ—
   pack ထည့်ထားပြီးလား နဲ့ `nvidia-smi -L` အလုပ်လုပ်လား ပေါ်မူတည်ပါတယ်။
2. NVIDIA GPU ရှိရင် official NVIDIA driver ကို အရင် install လုပ်ပြီး `nvidia-smi -L`
   စစ်ပါ။ Linux မှာ CUDA 12.8 ကို ထောက်ပံ့တဲ့ driver လိုပါတယ်။
3. **Download GPU Support Pack** ကိုနှိပ်ပါ။ Progress bar သုံးခု— Download ZIP,
   Models (8 XLANCE MSR), NVIDIA CUDA Driver— နဲ့ ဂဏန်း percent တွေကို ကြည့်ပါ။
   Download ပြီး ZIP SHA-256 နဲ့ file တစ်ခုချင်းစီရဲ့ SHA-256 ကို စစ်ပါတယ်။
   Pack က ~4.77 GB ဖြစ်လို့ disk free space ~10 GB လိုပါတယ်။
4. အောင်မြင်သွားရင် **Model** selector ထဲက XLANCE MSR Multi-track/Vocals-only (NVIDIA GPU)
   options တွေ enable ဖြစ်ပါလိမ့်မယ်။ NVIDIA GPU/driver မရှိရင် pack ကို
   download/checksum စစ်လို့ရပေမဲ့ status က `GPU not ready` ဆက်ဖြစ်နေပြီး GPU options
   disable ဖြစ်နေပါမယ်။ Default Spleeter 2stems (CPU) ကို ဆက်သုံးနိုင်ပါတယ်။
5. Download လုပ်ပြီးနောက် driver ပြောင်းရင် app ကို ပြန်ဖွင့်ပြီး status အသစ်ကို ယူပါ။
   Windows 11 pack က NVIDIA driver instructions only (~1 KB) ဖြစ်ပြီး Windows portable
   app ထဲမှာ weights/CUDA runtime ပါပြီးသားပါ။ အသေးစိတ် flow၊ storage path နဲ့
   pack build/update နည်းကို [10_support_gpu_pack.md](10_support_gpu_pack.md) မှာ ကြည့်ပါ။

Android client app ကို `android_client_app/` ထဲမှာ Kotlin native နဲ့ ပေးထားပါတယ်။
Debug APK ထုတ်ရန်—

```bash
cd android_client_app
chmod +x scripts/build_debug_apk.sh
./scripts/build_debug_apk.sh
```

`romrobotics/android_app_builder:ubuntu22.04` image ကို သုံးပြီး
`android_client_app/build/RhythmokieClient-debug.apk` ထုတ်ပေးပါတယ်။
Android phone မှာ install လုပ်ပြီး WiFi Stream tab ရဲ့ QR ကို scan ဖတ်ကာ
lyrics/chords ကို real time ကြည့်နိုင်ပါတယ်။ အသေးစိတ်ကို
[08_android_client_app.md](08_android_client_app.md) မှာ ကြည့်ပါ။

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
    stem_*.wav             Spleeter/XLANCE separated vocal/instrument tracks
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

## AI models နဲ့ build

- Default **Spleeter 2stems** က ONNX Runtime CPU နဲ့ vocal ကိုဖယ်ပြီး vocals + instrumental
  ထုတ်ပါတယ်။ Model catalog က `src/rhythmokie/resources/spleeter_models.json` ဖြစ်ပြီး
  SHA-256 စစ်ထားတဲ့ weights ~78.6 MB ဖြစ်ပါတယ်။ TensorFlow/Spleeter package ထပ်မလိုပါ။
- Official [Ultimate Vocal Remover GUI source](https://github.com/Anjok07/ultimatevocalremovergui)
  ရဲ့ headless inference ကို XLANCE MSR modes အတွက် app ထဲ ပေါင်းစပ်ထားပါတယ် (UVR6 code, MIT license)။
- XLANCE MSR weights က UVR catalog မှာ MIT license ထုတ်ဖော်ထားတဲ့ 8 models ဖြစ်ပါတယ်။
  အမည်နဲ့ license detail ကို `readme/05_ai_models.md` မှာ ကြည့်ပါ။
- Studio ရဲ့ **Model** selector မှာ Spleeter 2stems (CPU default), 8-stem Multi-track (NVIDIA GPU)
  နဲ့ Vocals-only (NVIDIA GPU) ကို ရွေးနိုင်ပါတယ်။ XLANCE MSR mode နှစ်ခုလုံးက NVIDIA CUDA
  GPU ကို မဖြစ်မနေလိုပြီး CPU fallback မရှိပါ။ Vocals-only က Vocal model တစ်ခုတည်း run
  ပြီး ကျန်အသံကို `Instrumental` အဖြစ်တွက်ပေးပါတယ်။
- Base AppImage မှာ Spleeter CPU weights (~78.6 MB) ပဲပါပြီး GPU stack မပါပါဘူး။
  **Support** tab က **Download GPU Support Pack** နဲ့ OS အလိုက် models 8 ခုနဲ့ CUDA runtime
  wheels ကို download/checksum verify လုပ်ပြီးမှ GPU models ကို ရွေးနိုင်ပါတယ်။
  Pack install ပြီးသားဖြစ်ပေမဲ့ NVIDIA GPU/driver မရှိရင် GPU option ကို မဖွင့်ပါဘူး။
  Windows portable build မှာတော့ weights/CUDA runtime ပါပြီးသားဖြစ်ပြီး Support tab
  Windows 11 pack က instructions only ဖြစ်ပါတယ်။ Source setup မှာ ပထမခွဲချိန်
  လိုအပ်တဲ့ model cache ကိုသာ download လုပ်ပါတယ်။ အသေးစိတ်ကို
  [10_support_gpu_pack.md](10_support_gpu_pack.md) မှာ ကြည့်ပါ။
- Builder ကို ပြန်တည်ဆောက်ရန် repository root မှာ—

  ```bash
  # Ubuntu 22.04 builder
  docker build --network host --file .rom_docker/Dockerfile \
    --tag romrobotics/rhythmokie_builder:22.04 .

  # Ubuntu 26.04 builder
  docker build --network host --file .rom_docker/Dockerfile.ubuntu26 \
    --tag romrobotics/rhythmokie_builder:26.04 .
  ```

  AppImage ထုတ်ရန် `docker run` command မှာ tag ကို `22.04` သို့မဟုတ် `26.04` ရွေးသုံးနိုင်ပါတယ်။
  အသေးစိတ်ကို [01_how_to_build_docker_image.md](01_how_to_build_docker_image.md) နဲ့
  [02_how_to_build_appimage.md](02_how_to_build_appimage.md) မှာ ကြည့်ပါ။

Lyrics၊ original chords၊ AI chord data၊ sync points နဲ့ song library တွေကို user computer မှာပဲ
သိမ်းပါတယ်။ Container image၊ Windows ZIP နဲ့ repository ထဲ ထည့်သွင်းဖြန့်ဝေခြင်း မလုပ်ပါ။
Imported sheet ရှိပြီးသားဆိုရင် နောက်တစ်ခါ ဖွင့်ဖို့ website ကို ပြန်ဆက်သွယ်စရာ မလိုပါ။
YouTube song အသစ် download နဲ့ sheet link အသစ် import လုပ်ချိန်မှာ internet လိုပါတယ်။
