# Audio Output, Dual Device & Future Hardware Mixer/Recorder Plan

## လက်ရှိ Implement လုပ်ပြီးသား Audio Engine

Rhythmokie ရဲ့ playback ကို `QMediaPlayer` တစ်ခုချင်းစီကနေ output device တစ်ခုဆီပဲ
ပို့တဲ့နေရာကနေ **shared PCM mixer + multiple `QAudioSink` outputs** ဖြစ်အောင်
ပြောင်းထားပါတယ်။

```text
Playback modes / stems (WAV)
        │
        ▼
StreamingMixer (44.1 kHz stereo, sample-accurate layer mix)
  ├── layer enabled / muted
  ├── layer gain
  └── master gain
        │
        ▼
  one shared float32 PCM block
        │
        ├── PcmConverter + StreamingResampler ──► QAudioSink ──► Output 1
        │        (device format/rate)              (e.g. speaker)
        │
        └── PcmConverter + StreamingResampler ──► QAudioSink ──► Output 2
                 (device format/rate)              (e.g. headphones)
```

အဓိက module တွေက—

- `src/rhythmokie/engine/mixer.py`
  - `LayerSpec` — file/stem layer တစ်ခုရဲ့ key, path, gain, enabled
  - `StreamingMixer` — 44.1 kHz stereo WAV layers များကို block လိုက် mix လုပ်ခြင်း၊
    seek/layer toggle/gain/master gain ပြောင်းခြင်း
  - `StreamingResampler` — block-by-block continuous resampling (ဥပမာ 44.1 kHz → 48 kHz)
  - `PcmConverter` — Float32 stereo mix ကို device ရဲ့ sample format (`float32`,
    `int16`, `int32`, `uint8`) နဲ့ mono/stereo channel အဖြစ် ပြောင်းခြင်း
  - `prepare_audio_source` — MP3/M4A စတဲ့ non-WAV source ကို FFmpeg နဲ့
    verified 44.1 kHz stereo WAV cache ထဲ decode လုပ်ခြင်း
- `src/rhythmokie/ui/audio_engine.py`
  - `AudioEngine` — transport (play/pause/stop/seek), position/duration signals,
    shared mixer နဲ့ output devices ကို ထိန်းချုပ်ခြင်း
  - `AudioOutputSink` — device တစ်ခုချင်းစီအတွက် `QAudioSink` နဲ့ converter
  - `choose_output_format` — device ရဲ့ preferred rate/format နဲ့ support စစ်ပြီး
    format ရွေးခြင်း
  - `list_output_devices` — `QMediaDevices.audioOutputs()` က device list
- `src/rhythmokie/ui/main_window.py`
  - **Audio Output** tab — Output 1 / Output 2 device selectors
  - device တစ်ခုချင်းစီအတွက် Volume slider နဲ့ Master Volume slider
  - Output 1/2 တစ်ခုချင်းစီအတွက် Left/Right speaker beep test buttons
  - device selection နဲ့ volume ကို `QSettings` မှာ သိမ်းခြင်း
  - device hot-plug ဖြစ်ရင် combo list နဲ့ active output ကို refresh လုပ်ခြင်း
  - YouTube queue & library / Local audio tools tab များထဲမှာ playback · lyrics ·
    practice controls ကို သက်ဆိုင်ရာ tab နဲ့အတူ ပြခြင်း
  - Audio Output/WiFi Stream/Support/About tab များမှာ playback panel ကို မပြဘဲ
    သက်ဆိုင်ရာ content ကိုသာ ပြခြင်း

## အသုံးပြုနည်း — Headphone နဲ့ Speaker တစ်ပြိုင်တည်း

1. Main window ရဲ့ **Audio Output** tab ကို ဖွင့်ပါ။
2. **Output 1** — primary device (ဥပမာ speaker သို့မဟုတ် headphone) ကို ရွေးပါ။
3. **Output 2** — ဒုတိယ device ကို ရွေးပါ။ Default က `Off (single output)` ဖြစ်ပါတယ်။
   Headphone နဲ့ speaker တစ်ပြိုင်တည်း နားထောင်ချင်ရင် ဥပမာ Output 1 = Speaker,
   Output 2 = Headphone ရွေးပါ။
4. Output 1 နဲ့ Output 2 အတွက် **Vol** slider ကို သီးခြားချိန်ပါ။
   Output နှစ်ခုလုံးအပေါ် တစ်ပြိုင်တည်း သက်ရောက်စေချင်ရင် **Master volume** slider
   ကို သီးခြားချိန်ပါ။
5. Speaker အသံစမ်းချင်ရင် Output 1/2 row ရဲ့ **L / R speaker icon buttons** ကို
   နှိပ်ပါ။ 880 Hz beep ကို ရွေးထားတဲ့ device ရဲ့ left သို့မဟုတ် right channel တစ်ခုတည်း
   မှာ 320 ms ထွက်ပါတယ်။ Output 2 ကို `Off (single output)` ထားချိန်မှာ Output 2
   test buttons တွေ disable ဖြစ်နေပါတယ်။ Beep မထွက်ရင် device selector၊ Output
   Volume နဲ့ Master volume ကို စစ်ပါ။
6. ရွေးထားတဲ့ device နဲ့ volume တွေကို `QSettings` မှာ မှတ်ထားလို့ app ပြန်ဖွင့်ရင်
   ပြန်သုံးပါတယ်။

### အရေးကြီးတဲ့မှတ်ချက်များ

- Device နှစ်ခုကို **တူညီတဲ့ mixed PCM block** ကို ပို့ပေးပါတယ်။ Source ကို
  နှစ်ခါ decode/mix မလုပ်ပါ။
- Headphone + speaker ကို room တစ်ခုတည်းမှာ တစ်ပြိုင်တည်းဖွင့်ရင် acoustic echo
  ဖြစ်နိုင်ပါတယ်။ လိုအပ်ရင် Output 2 ကို `Off` လုပ်ထားပါ။
- Bluetooth speaker/headphone တွေမှာ codec latency ပိုများနိုင်ပါတယ်။ လက်ရှိ version မှာ
  per-device delay trim UI မပါသေးပါ။ (နောက်ထပ် phase အဖြစ် စီစဉ်ထားပါတယ်။)
- Device နှစ်ခုရဲ့ clock ကွာခြားမှုကို buffer (approx. 200ms) နဲ့ ယေဘုယျအားဖြင့်
  ထိန်းထားပါတယ်။ မိနစ်ရှည်အထိ တိကျမှုလိုရင် Linux PulseAudio/PipeWire combine-sink
  သို့မဟုတ် နောက်ထပ် drift correction ကို အသုံးပြုနိုင်ပါတယ်။
- Audio output device မရှိရင် app error ပြပြီး **silent software clock** နဲ့ playback
  UI ကို ဆက်ထိန်းပါတယ်။ (Headless test/CI အတွက်လည်း အဆင်ပြေပါတယ်။)
- Android client ကို audio stream မပို့ပါ။ Android client က lyrics/chords/playback state
  ကိုသာ WiFi Stream ကနေ ရယူပါတယ်။

## Format negotiation / Resampling

- Mixer ရဲ့ internal format က **44.1 kHz stereo float32** ဖြစ်ပါတယ်။
- Device တစ်ခုချင်းစီအတွက် `QAudioFormat` ကို Float → Int16 → Int32 order နဲ့
  device support စစ်ပါတယ်။ Preferred sample rate ကို အရင်စမ်းပြီး 44.1k/48k ကို
  ဆက်စမ်းပါတယ်။
- Device က 48 kHz လိုရင် `StreamingResampler` က block တစ်ခုချင်းစီကို
  linear interpolation နဲ့ ဆက်တိုက် resample လုပ်ပါတယ်။
- Output 2 ဘယ်လို format/rate ဖြစ်ဖြစ် Output 1 နဲ့ Output 2 ကို
  mixer block တစ်ခုတည်းကနေ ခွဲပို့ပါတယ်။

## Testing

Pure mixer/converter tests ကို `tests/test_audio_mixer.py` မှာ ထည့်ထားပါတယ်—

- multi-layer mix + gain + mute + seek
- short layer padding + empty layer
- continuous resampler across block boundaries
- Int16/Float32/mono conversion

Qt audio engine နဲ့ MainWindow output device selector ကို `tests/test_ui.py` နဲ့
`tests/test_stream.py` တွေမှာ စစ်ပါတယ်။

## နောင်ကျရန် Special Hardware Mixer နဲ့ Recording Plan

လက်ရှိ engine ကို shared block mixer အနေနဲ့ တည်ဆောက်ထားလို့ နောင်ကျရင်
special hardware device တွေကို ချဲ့ထွင်နိုင်အောင် အခြေခံထားပြီးသားဖြစ်ပါတယ်။

### Planned architecture

```text
Future hardware input channels
  ├── USB audio interface / multichannel ADC (QAudioSource / native backend)
  ├── Vocal mic channel   ─┐
  ├── Guitar/line channel ─┼─► InputChannel gain/mute/solo/pan/monitor
  ├── Aux / keyboard      ─┘              │
  │                                       ▼
Playback/stem layers ───────────► Full mixer bus ──► Output 1 / Output 2
                                      │
                                      └──► Recording bus tap
                                             ├── stereo master WAV
                                             └── multitrack / stem WAVs
```

### Planned components (future phase)

- `InputChannel` abstraction — hardware/audio input stream တစ်ခုကို mixer layer
  အဖြစ် ထည့်နိုင်ခြင်း
- Per-channel **Gain / Mute / Solo / Pan / Monitor route**
- Hardware input latency measurement နဲ့ monitoring latency compensation
- **Recording bus** — master mix ကို WAV recording လုပ်ခြင်း၊ နောက်ပိုင်း
  multitrack (channel တစ်ခုချင်းစီ) recording
- Special hardware device support — USB audio interface၊ multichannel mixer၊
  low-latency audio backend များ အတွက် device manager extension
- Recorded files ကို user library/export folder ထဲမှာ သီးခြား save လုပ်ခြင်း

လက်ရှိ version မှာ **dual output + shared PCM mixer + per-layer stem control**
ကို အသုံးပြုနိုင်ပြီး hardware input/recording feature သည် နောက်ထပ် development phase
ဖြစ်ပါတယ်။
