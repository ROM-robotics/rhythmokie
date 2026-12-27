# Rhythmokie

သီချင်းထဲက vocal နဲ့ instrument tracks ခွဲခြင်း၊ ဖွင့်/ပိတ် mix လုပ်ခြင်း၊ chord + lyrics
ကြည့်ဆိုခြင်းအတွက် Python / PySide6 desktop app ဖြစ်ပါတယ်။ Default vocal removal က
**Spleeter 2stems** ကို CPU ပေါ်မှာ ONNX Runtime နဲ့ local run ပြီး vocal နဲ့ instrumental
နှစ်ခုကိုသာ ခွဲပေးပါတယ်။ NVIDIA GPU ရှိရင် **XLANCE MSR** multi-track (8 stems) သို့မဟုတ်
vocals-only mode ကို ရွေးနိုင်ပါတယ်။ Model အသစ် train လုပ်ဖို့ မလိုပါ။ Audio ကို
server ပေါ် upload မလုပ်ပါ။ Lyrics/chords နဲ့ playback state ကို တူညီတဲ့ WiFi ပေါ်က
Android client တွေဆီ stream ပို့တဲ့ **WiFi Stream** tab ပါပြီး default ON ဖြစ်ကာ
မပို့ချင်ရင် off လုပ်နိုင်ပါတယ်။ **About** tab မှာ creator နဲ့ CPU/GPU models၊
streaming အသုံးပြုနည်း အတိုချုပ် ပါပါတယ်။

Container image ကို [`docker build` guide](readme/01_how_to_build_docker_image.md) အတိုင်း
တည်ဆောက်ပါ။ Python modules၊ build tools နဲ့ AI model weights တွေကို image ထဲမှာ ကြိုထည့်ပါတယ်။
ပြီးရင် [`docker run` နဲ့ AppImage build နည်း](readme/02_how_to_build_appimage.md) ကို သုံးပါ။
Windows အတွက် [Windows portable build guide](readme/06_windows_build.md) ရှိပါတယ်။
Lyrics/chords user data ကို image ထဲမထည့်ဘဲ user စက်မှာပဲ သိမ်းပါတယ်။

Desktop က **Share** tab နဲ့ ready songs ရဲ့ audio/lyrics/chords/practice files ကို
`.rkpack` playlist အဖြစ် export လုပ်ပြီး တူညီတဲ့ WiFi ပေါ်က Rhythmokie device တွေဆီ
**RKSHARE/1** custom protocol နဲ့ ပို့နိုင်ပါတယ်။ iPad အတွက် model-free player SwiftUI
app ကို [`apple/`](apple/README.md) မှာ ထည့်ထားပြီး iPad ပေါ်မှာ separation model
မလိုဘဲ လက်ခံရရှိတဲ့ playlist pack ကို ဖွင့်နိုင်ပါတယ်။ လုပ်ငန်းစဉ်/TestFlight
အကြောင်းကို [iPad player + desktop Share plan](readme/11_ios_ipad_standalone_plan.md)
မှာ ကြည့်ပါ။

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
UVR6 inference အတွက် Python 3.11+ နဲ့ PyTorch / Torchaudio 2.9.1 လိုပါတယ်။ Default
Spleeter 2stems က CPU ပေါ်မှာ ONNX Runtime နဲ့သာ run ပြီး TensorFlow/Spleeter package
ထပ်မလိုပါ။ Source setup မှာ ပထမ separation လုပ်ချိန် Spleeter model weights ~78.6 MB ကို
download လုပ်ပါတယ်။ XLANCE MSR mode ရွေးမှ UVR weights ~1.64 GB ကို download လုပ်ပါတယ်။
AppImage base build ထဲမှာ Spleeter CPU weights ပဲပါပြီး XLANCE MSR weights နဲ့ CUDA
runtime ကို Support tab က **Download GPU Support Pack** နဲ့ လိုအပ်မှ download လုပ်ပါတယ်။
NVIDIA GPU နဲ့ CUDA driver ရှိရင် XLANCE MSR mode တွေကို သုံးနိုင်ပါတယ်။ အသေးစိတ်ကို
[Support tab & GPU Support Pack guide](readme/10_support_gpu_pack.md) မှာ ကြည့်ပါ။ XLANCE MSR က
CUDA ကို မဖြစ်မနေလိုပြီး CPU fallback မရှိပါ။ GPU မရှိရင် default Spleeter 2stems (CPU)
ကို ဆက်သုံးပါ။

Manual setup:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python .rom_docker/install_torch.py --cache .cache/torch-cuda-wheels
python -m pip install -e '.[separation,dev]'
python -m rhythmokie
```

CUDA wheel က CPU ပေါ်မှာလည်း install/load လုပ်နိုင်ပါတယ်။ Default Spleeter 2stems က
CPU ပေါ်မှာသာ run ပါတယ်။ XLANCE MSR models ကို ရွေးရင် CUDA ရှိမှသာ run ပြီး CUDA မရှိရင်
`XLANCE MSR requires an NVIDIA CUDA GPU` error နဲ့ ရပ်ပါတယ်။ CPU fallback မရှိပါ။

## YouTube queue နဲ့ သိမ်းထားတဲ့ သီချင်းများ

1. App ဖွင့်ပြီး **YouTube queue & library** tab မှာ YouTube video link တွေကို
   **တစ်ကြောင်းတစ်ခု** paste လုပ်ပါ။ **Add to queue** ကိုနှိပ်ပါ။ Queue မရှိသေးရင်
   အလိုလျောက် စတင်ပြီး **Start / Resume** က pause ထားတာကို ပြန်ဆက်ဖို့ သုံးပါတယ်။
2. သီချင်းတွေကို တစ်ပုဒ်ချင်း audio download → AI vocal removal → chord/key/BPM ခန့်မှန်း →
   **Ready** အဖြစ် ဆက်တိုက် သိမ်းပါတယ်။ Default **Spleeter 2stems (CPU)** က vocal ကို
   ဖယ်ပြီး vocals + instrumental နှစ်ခုထုတ်ပါတယ်။ **XLANCE MSR** multi-track ကို ရွေးရင်
   vocals/guitar/keys/synth/bass/drums/percussion/orchestra stems တွေထုတ်ပါတယ်။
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
- **Queue/table row ကို touch / click ၁ ချက်** — Ready သီချင်းကို play ပါတယ်။
  **touch / click ၃ ချက်** — သီချင်းကို queue/table ထဲကနေ remove လုပ်ပြီး
  library folder ကိုပါ ဖျက်ပါတယ်။ လက်ရှိ process လုပ်နေတဲ့ သီချင်းကိုတော့
  Cancel current မလုပ်ခင် remove မလုပ်နိုင်ပါဘူး။
- **Clear playlists** (trash icon) — confirmation မေးပြီး songs အားလုံးနဲ့
  သူတို့ရဲ့ library folders/files ကို ဖျက်ပါတယ်။ Queue busy ဖြစ်နေစဉ်
  သို့မဟုတ် list ဗလာဖြစ်နေရင် button က disabled ဖြစ်ပါတယ်။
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

## WiFi Stream နဲ့ About tab

- **WiFi Stream** tab က သီချင်း title၊ playing/paused၊ position/time၊ လက်ရှိ lyric line
  နဲ့ chord၊ AI chord timeline၊ sheet chord/lyric events နဲ့ mix state (Vocal/Rhythm/model/device)
  တွေကို local WiFi ပေါ်က Android client တွေဆီ stream ပို့ပါတယ်။ Audio ကို မပို့ပါ။
- Stream က **default ON** ဖြစ်ပြီး tab ထဲက checkbox နဲ့ off/on လုပ်နိုင်ပါတယ်။ Setting ကို
  မှတ်ထားလို့ နောက်ဖွင့်ချိန်မှာ ရွေးထားတာကို ပြန်သုံးပါတယ်။
- Tab မှာ **IP address, port, protocol** နဲ့ QR ကို ပြထားပါတယ်။ Default port က **8765**
  ဖြစ်ပြီး port ကို ပြောင်းနိုင်ပါတယ်။ QR payload က
  `http://<ip>:<port>/connect?protocol=http-sse` ဖြစ်ပြီး Android client က scan ဖတ်ကာ
  automatically connect လုပ်နိုင်ပါတယ်။
- Protocol က **HTTP + SSE (JSON)** ပါ။ Endpoints တွေက `/connect` (manifest)၊ `/state`
  (လက်ရှိ JSON snapshot) နဲ့ `/events` (Server-Sent Events; event အမည် `state`) ဖြစ်ပါတယ်။
  Android client က `/events` ကို subscribe လုပ်ရင် lyric line/chord/time အပြောင်းအလဲကို
  realtime ရပြီး `/state` ကို poll လုပ်လည်း ရပါတယ်။
- Computer နဲ့ Android ဖုန်းက တူညီတဲ့ WiFi/LAN ပေါ်မှာ ရှိရပါမယ်။ Firewall ရှိရင် default
  port **8765 TCP** (သို့မဟုတ် ပြောင်းထားတဲ့ port) ကို local network အတွက် ဖွင့်ပေးပါ။
- **About** tab မှာ `R O M  D Y N A M I C S  Co.,Ltd` မှ ဖန်တီးထားကြောင်း၊ default Spleeter
  2stems CPU model၊ optional XLANCE MSR CUDA GPU models နဲ့ WiFi stream အသုံးပြုနည်းကို
  အတိုချုပ် ရှင်းပြထားပါတယ်။
- **Android client app** က `android_client_app/` ထဲမှာ Kotlin native နဲ့ ပါပါတယ်။ QR scan
  ပြီး `/connect` → `/events` SSE ကနေ lyrics/chord/playback state ကို real time ပြပါတယ်။
  Debug APK ထုတ်ရန် `android_client_app/scripts/build_debug_apk.sh` ကို run ပါ။ Script က
  `romrobotics/android_app_builder:ubuntu22.04` image ကို သုံးပြီး
  `android_client_app/build/RhythmokieClient-debug.apk` ထုတ်ပေးပါတယ်။
  အသေးစိတ်ကို [Android client guide](readme/08_android_client_app.md) နဲ့
  [android_client_app/README.md](android_client_app/README.md) မှာ ကြည့်ပါ။

## Share tab (WiFi playlist pack + RKSHARE/1)

- **Share** tab က ready songs တွေကို playlist pack (`.rkpack`) အဖြစ် export လုပ်ပြီး
  တူညီတဲ့ WiFi/LAN ပေါ်က တခြား Rhythmokie device (iPad player သို့မဟုတ် desktop)
  တွေဆီ ပို့ပါတယ်။ Pack ထဲမှာ audio files၊ pre-rendered Vocal/Rhythm tracks၊ stems၊
  lyrics/chords/practice files တွေ ပါဝင်ပြီး desktop backup (`manifest.json`,
  `format: rhythmokie-backup`, `version: 1`) နဲ့လည်း compatible ဖြစ်ပါတယ်။
  ထပ်ဆောင်း `player` (`format: rhythmokie-playlist`) section က model-free iPad
  player အတွက် tracks/stems/lyrics/chords ကို ဖော်ပြပါတယ်။
- Pack ထဲက WAV playback tracks/stems တွေကို lossless **FLAC** အဖြစ် ပြောင်းပြီး
  `ZIP_STORED` နဲ့ ရေးထားလို့ LAN ပေါ်မှာ file size သိသိသာသာသေးပြီး iPad က
  external ZIP library မလိုဘဲ ဖတ်နိုင်ပါတယ်။ Export/Send လုပ်ချိန် FLAC ပြောင်းရန်
  FFmpeg ကို သုံးပြီး desktop library ထဲက မူရင်း WAV files တွေကို မပြောင်းပါဘူး။
- **RKSHARE/1 protocol** — UDP broadcast discovery port **47831** (default) နဲ့
  TCP transfer port **47830** (default) ကို သုံးပါတယ်။ Connection က
  `RHYTHMOKIE-SHARE/1\n` magic နဲ့ စပြီး 4-byte big-endian length + 1-byte type
  frames (JSON/binary/end) နဲ့ offer → accept → streamed chunks → size + SHA-256
  verify → result JSON အစဉ်အတိုင်း ပို့ပါတယ်။
- Tab ထဲမှာ receiver ON/OFF၊ device/IP/port/protocol status၊ ready songs list၊
  `Scan WiFi` device discovery၊ `Export pack…`၊ `Send to device` နဲ့ disk ကနေ
  `.rkpack`/ZIP `Import` လုပ်နိုင်ပါတယ်။ Ready songs list အပေါ်က **Select all**
  checkbox က default checked ဖြစ်ပြီး export/send လုပ်ရင် ရွေးထားတဲ့ songs တွေကိုပဲ
  ထည့်ပါတယ်။ လက်ခံရရှိတဲ့ pack ကို desktop library ထဲ
  `restore_backup` နဲ့ ပြန်ထည့်ပေးလို့ stems/lyrics/chords features တွေ
  separation model ပြန် run စရာမလိုဘဲ ပြန်ရပါတယ်။
- Computer/device တွေက တူညီတဲ့ WiFi/LAN ပေါ်မှာ ရှိရပါမယ်။ Firewall ရှိရင် default
  port **47830 TCP** နဲ့ **47831 UDP** (သို့မဟုတ် ပြောင်းထားတဲ့ port) ကို local
  network အတွက် ဖွင့်ပေးပါ။ Port ကို busy ဖြစ်ရင် fallback ephemeral port ကို
  သုံးပြီး discovery reply ထဲမှာ တကယ့် port ကို ပြန်ပေးပါတယ်။

## Support tab နဲ့ GPU Support Pack

- **Support** tab က လက်ရှိ OS အတွက် GPU Support Pack ကို download/checksum verify/install
  လုပ်ပေးပါတယ်။ Tab မှာ `Target: <OS> · GPU ready/not ready` status၊ progress bar
  သုံးခု (Download ZIP, Models, NVIDIA CUDA Driver) နဲ့ ဂဏန်း percentage တွေ ပြပါတယ်။
- Status က **runtime မှာ တွက်တာ** ဖြစ်ပြီး pack install ပြီးလား၊ `nvidia-smi -L`
  အလုပ်လုပ်လား ပေါ်မူတည်ပါတယ်။ Pack မထည့်ရသေးရင် သို့မဟုတ် NVIDIA driver မရှိရင်
  `GPU not ready` ပြပြီး XLANCE MSR model options တွေ disable ဖြစ်နေပါတယ်။
- NVIDIA GPU မရှိရင်တောင် download/checksum စစ်လို့ရပါတယ်။ Pack ~4.77 GB အတွက်
  download + extract အတွက် disk space ~10 GB လိုပါတယ်။ Pack ကို user data folder ထဲမှာပဲ
  သိမ်းပြီး system Python/AppImage ကို မပြင်ပါဘူး။ Windows 11 pack က NVIDIA driver
  instructions only ဖြစ်ပါတယ်။
- အသေးစိတ်လုပ်နည်း၊ checksum အဆင့်များ၊ pack build/update နည်းနဲ့ ပြဿနာဖြေရှင်းခြင်းကို
  [Support tab & GPU Support Pack guide](readme/10_support_gpu_pack.md) မှာ ကြည့်ပါ။

## Track controls နဲ့ playback

- Default **Spleeter 2stems** သီချင်းမှာ **Vocals** နဲ့ **Instrumental** stem နှစ်ခုကို
  playback လုပ်နေစဉ် on/off လုပ်နိုင်ပါတယ်။ အစမှာ Vocals ပိတ်ပြီး Instrumental
  ဖွင့်ထားတဲ့ karaoke mix အဖြစ်စတင်ပါတယ်။
- **XLANCE MSR Multi-track** သီချင်းမှာ **Vocals**, **Guitar**, **Keys/Piano**, **Synth**,
  **Bass**, **Drums**, **Percussion**, **Orchestra** နဲ့ **Other/Remainder** တို့ကို
  တစ်ခုချင်း on/off လုပ်နိုင်ပါတယ်။
- **Model** မှာ Spleeter 2stems (CPU default), XLANCE MSR Multi-track (NVIDIA GPU) သို့မဟုတ်
  XLANCE MSR Vocals only (NVIDIA GPU) ကို ရွေးနိုင်ပါတယ်။ Device selector က model အလိုက်
  lock ဖြစ်ပြီး Spleeter က CPU၊ XLANCE MSR က CUDA သာ သုံးပါတယ်။ Vocals-only mode မှာ
  Instrumental stem ကို original အသံထဲက Vocal stem ကိုနုတ်ပြီး တွက်ပေးပါတယ်။
  YouTube queue နှင့် local audio job တွေအတွက်လည်း ရွေးထားတဲ့ mode ကိုသုံးပါတယ်။
- **Audio Output tab**: **Output 1** နဲ့ **Output 2** ကို ရွေးပြီး headphone နဲ့ speaker ကို
  တစ်ပြိုင်တည်း output ပို့နိုင်ပါတယ်။ Device တစ်ခုချင်းစီအတွက် Volume နဲ့ Master
  Volume ကို သီးခြားချိန်နိုင်ပြီး ရွေးထားတာကို မှတ်ထားပါတယ်။ နောင်ကျရင် special
  hardware/USB audio interface တွေကနေ input channel တစ်လိုင်းချင်းစီကို mixer
  အဖြစ်ထည့်ပြီး multitrack recording လုပ်နိုင်မယ့် architecture ကိုလည်း
  စီစဉ်ထားပါတယ်။ အသေးစိတ်ကို
  [Audio output & mixer plan](readme/09_audio_output_and_mixer_plan.md) မှာ ကြည့်ပါ။
- **YouTube queue & library** နဲ့ **Local audio tools** tab များထဲမှာ playback · lyrics ·
  practice controls များ ပါဝင်ပြီး **Audio Output**, **WiFi Stream**, **Share**, **Support**,
  **About** tab များမှာ သက်ဆိုင်ရာ content ကိုသာ ပြထားပါတယ်။
- **Vocal: On / Off** နဲ့ **Rhythm: On / Off** က older two-role practice mode တွေကို
  ထိန်းချုပ်ပါတယ်။ AI stem split သီချင်းအတွက် stem ခလုတ်တွေကို သုံးပါ။
- **Sing selected** — သီချင်းတစ်ပုဒ်လုံးရဲ့ chord နဲ့ lyrics ကို window အသစ်မှာ ကြည့်ဆိုပါ။

Toggle ပြောင်းချိန် သီချင်းကို အစက ပြန်မဖွင့်ဘဲ လက်ရှိအချိန်ကနေ ဆက်ပါတယ်။
Window အသစ်ထဲမှာလည်း Vocal/Rhythm controls နဲ့ Play/Pause၊ **Stop** ပါပါတယ်။ Stop က
playback ကိုရပ်ပြီး အချိန်ကို အစပြန်ထားပါတယ်။ Space နဲ့ Play/Pause
လုပ်နိုင်ပြီး အချိန်ကိုနှိပ်ကာ seek လုပ်နိုင်ပါတယ်။

Spleeter 2stems က instrumental ကို original mix ထဲက vocal ကိုနုတ်တာကြောင့် vocal +
instrumental ပြန်ပေါင်းရင် original mix ကို ပြန်ရပါတယ်။ XLANCE MSR က model တစ်ခုချင်းစီနဲ့
track ကို ခွဲထုတ်ပြီး `Other / Remainder` ကို ခန့်မှန်းထားတဲ့ stems များကို original ထဲက
နုတ်ထားတဲ့ ကျန်အသံအဖြစ်တွက်ပါတယ်။ AI separation က ခန့်မှန်းချက်ဖြစ်လို့ track
အချင်းချင်း တချို့အသံထပ်ပါနိုင်ပါတယ်။ Model/model code licenses နဲ့ attributions က output app
ထဲမှာ ပါပါတယ်။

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
- Default Spleeter 2stems mode က ONNX Runtime CPU နဲ့ vocal ကိုဖယ်ပြီး vocals +
  instrumental ကို ထုတ်ပါတယ်။ Model weights နှစ်ခုစုစုပေါင်း ~78.6 MB ဖြစ်ပါတယ်။
- XLANCE MSR Multi-track mode က model 8 ခုကို တစ်ပုဒ်အတွက် အစဉ်လိုက် run ပါတယ်။
  Vocals-only mode က Vocal model တစ်ခုတည်းကို run ပါတယ်။ XLANCE MSR mode နှစ်ခုလုံးက
  NVIDIA CUDA GPU ကို မဖြစ်မနေလိုပြီး CPU fallback မရှိပါ။ Model တစ်ခုချင်း ~204 MB၊
  စုစုပေါင်း ~1.64 GB ဖြစ်ပါတယ်။ Base AppImage မှာ Spleeter CPU weights (~78.6 MB) ပဲပါပြီး
  XLANCE MSR models 8 ခုနဲ့ CUDA runtime ကို Support tab က GPU Support Pack ဖြင့်
  download/checksum verify လုပ်ပြီးမှ သုံးနိုင်ပါတယ်။ (Windows portable build မှာတော့
  XLANCE weights နဲ့ CUDA runtime ကို app ထဲမှာ ပါပြီးသားဖြစ်ပါတယ်။)
- Official upstream code: [Ultimate Vocal Remover GUI](https://github.com/Anjok07/ultimatevocalremovergui)
  (MIT) နဲ့ Spleeter 2stems ONNX conversion အတွက်
  [sherpa-onnx-spleeter-2stems](https://huggingface.co/csukuangfj/sherpa-onnx-spleeter-2stems)
  (upstream [Spleeter](https://github.com/deezer/spleeter), MIT) ကို သုံးပါတယ်။
  GPU Support Pack နဲ့ Windows portable build ထဲက XLANCE MSR weights ကို MIT license ပါတဲ့
  catalog entries မှသာ ရွေးထားပါတယ်။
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

## App icon (platform အားလုံး တူညီ)

Linux AppImage၊ Windows executable၊ Android launcher နဲ့ iPad/iOS AppIcon အားလုံးကို
`.rom_docker/rhythmokie.svg` တစ်ခုတည်းကနေ generate ပါတယ်။ Icon ပြင်ပြီး platform
asset အားလုံးကို update/verify လုပ်ရန် repository root မှာ—

```bash
python3 scripts/sync_icons.py          # regenerate all platform icon assets
python3 scripts/sync_icons.py --check  # fail if committed assets are out of sync
```

Generated files — `.rom_docker/rhythmokie.png`/`rhythmokie.ico` (Linux/Windows)၊
`src/rhythmokie/resources/rhythmokie.png` (runtime window icon)၊
`apple/RhythmokiePad/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png`
(iOS) နဲ့ `android_client_app/app/src/main/res/mipmap-*/ic_launcher.png` (Android)။
Platform build တစ်ခုခုကို ပြန် build လုပ်မှ icon အသစ်ပါမယ်။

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
android_client_app/
  app/src/main/java/com/romrobotics/rhythmokie/client/
    MainActivity.kt      QR scan, connection, lyrics/chord realtime UI
    StreamClient.kt      HTTP manifest + SSE stream client and reconnect loop
    StreamEndpoint.kt    QR/URL validation
    PlaybackState.kt     stream JSON state parser
  scripts/build_debug_apk.sh  Android debug APK build with builder image
src/rhythmokie/
  __main__.py          App entry point
  ui/main_window.py    File/actions/player/chord table
  ui/jobs.py           Qt async process controller
  ui/library_panel.py  YouTube list, queue controls and ready song selection
  ui/queue.py          Sequential queue and exclusive library lock
  library.py           SQLite library, saved paths and recovery
  stream.py            WiFi HTTP/SSE playback-state server and manifest
  qr.py                Pure-Python QR encoder for scan-to-connect URL
  support.py           GPU Support Pack config, download, checksum and runtime paths
  worker.py            JSON progress/result protocol
  engine/audio.py      FFmpeg decoding and WAV mixing
  engine/mixer.py      Shared PCM streaming mixer, resampler and PCM converter
  engine/analysis.py   Key/BPM/chord estimates
  engine/pipeline.py   Cache, action routing and per-job exports
  engine/model_ids.py  Model IDs, Spleeter/CPU default and device locks
  engine/spleeter_separation.py  Default Spleeter 2stems CPU ONNX inference
  engine/uvr_separation.py  Optional UVR6 XLANCE MSR CUDA instrument stems
  engine/youtube.py    Audio-only YouTube downloader
  engine/prepare.py    Download → instrumental + chords → ready library item
  engine/practice.py   Vocal/Rhythm toggle modes and complete practice assets
  resources/spleeter_models.json  Pinned Spleeter URLs, license and SHA-256 hashes
  resources/uvr_models.json  Pinned XLANCE MSR URLs, licenses and SHA-256 hashes
  engine/lyrics.py     Optional user lyrics and TXT/LRC import
  engine/song_links.py StudioMaj7/Chordie chord/lyric sheet import
  engine/sheet_alignment.py Estimated sheet timing and manual sync points
  ui/song_sheet.py     Complete chord/lyrics window with synchronized playback
  ui/support_tab.py    One-button GPU Support Pack download and progress
  ui/audio_engine.py   Shared PCM engine + dual QAudioSink output fan-out
  ui/stream_tab.py     WiFi stream toggle, IP/port/protocol details and QR
  share.py             Playlist pack export and RKSHARE/1 LAN protocol
  ui/share_tab.py      WiFi playlist send/receive/import tab
  ui/about_tab.py      Creator, CPU/GPU model and streaming summary
  ui/theme.py          Shared color profile 2, palette, controls and dialogs
```

Reference APIs: [ONNX Runtime](https://onnxruntime.ai/docs/),
[Qt media player](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaPlayer.html),
[librosa](https://librosa.org/doc/latest/index.html).
