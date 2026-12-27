# iPad Player + Desktop Share Plan (RKSHARE/1)

## ရည်ရွယ်ချက်

Rhythmokie ကို **desktop = model host**, **iPad = model-free player** ဆိုပြီး
နှစ်ပိုင်းခွဲထားပါတယ်။ Separation models (Spleeter/ONNX, XLANCE MSR/CUDA)၊
YouTube downloader၊ FFmpeg/Python runtime နဲ့ analysis တွေကို desktop
(Python/PySide6, Windows/Linux) မှာပဲ run ပါတယ်။ Desktop က ပြီးသား songs တွေကို
playlist pack (`.rkpack`) အဖြစ် export လုပ်ပြီး **Share** tab ကနေ တူညီတဲ့
WiFi/LAN ပေါ်က iPad ဆီ **RKSHARE/1** custom protocol နဲ့ ပို့ပါတယ်။ iPad က
လက်ခံရရှိတဲ့ pack ကို playlist အဖြစ် install လုပ်ပြီး pre-rendered
tracks/stems/lyrics/chords တွေကို ဖွင့်ပါတယ်။

- Target devices — iPad Pro 12.9" 2nd gen (2017, A10X, 4 GB RAM, iPadOS 17 အထိ) နဲ့
  iPad Pro 11" M4 (2024)
- Deployment target — **iPadOS 17.0**, iPad only (`TARGETED_DEVICE_FAMILY = 2`)
- iPad stack — SwiftUI, AVFoundation/AVAudioEngine, CryptoKit (SHA-256), BSD sockets
- Desktop stack — Python/PySide6 + PySide6 Share tab; models တွေ desktop ပေါ်မှာပဲ

## Tabs

### iPad (`apple/RhythmokiePad`)

| Tab | အလုပ်လုပ်တာ |
| --- | --- |
| **Playlists** | Received/imported playlists နဲ့ songs စာရင်း၊ `.rkpack`/ZIP import၊ raw audio import၊ delete |
| **Player** | Play/pause/stop/seek၊ Vocals/Rhythm mode toggle (position/play state မပျက် track ပြောင်း)၊ stem audition၊ chord strip + key/BPM၊ timed lyrics highlight |
| **Share** | WiFi receiver ON/OFF၊ device name၊ RKSHARE/1 status/port၊ Files ကနေ pack import |
| **Settings** | Audio route picker (AirPlay/Bluetooth)၊ volume၊ Left/Right/Both 880 Hz beep test၊ About/version |

**ဖြုတ်လိုက်တဲ့ iPad tabs** — `Audio Output` နဲ့ `About` သီးသန့် tab မလိုတော့ဘဲ
`Settings` ထဲ ပေါင်းထည့်ထားပါတယ်။ မူလ `Library` tab ကို `Playlists` လို့
အမည်ပြောင်းထားပါတယ်။

### Desktop (Windows/Linux)

လက်ရှိ tabs အားလုံး ကျန်ထားပြီး `Share` tab အသစ်ထည့်ထားပါတယ်—

`YouTube queue & library`, `Local audio tools`, `Audio Output`, `WiFi Stream`,
**`Share`**, `Support`, `About`

Desktop Share tab က—

- ready songs list အပေါ်က **Select all** checkbox (default checked) နဲ့ songs ရွေးပြီး
  playlist အမည်နဲ့ `.rkpack` export
- တူညီတဲ့ WiFi ပေါ်က device တွေကို UDP discovery + TCP probe နဲ့ ရှာ
- pack ကို RKSHARE/1 နဲ့ ပို့
- တခြား desktop/iPad ကနေ ပို့လာတဲ့ pack ကို လက်ခံပြီး
  `restore_backup` နဲ့ library ထဲ ပြန်ထည့် (stems/lyrics/chords/practice
  features အားလုံး ပြန်ရ၊ ပြန် separate လုပ်စရာ မလို)
- disk ကနေ `.rkpack`/ZIP ကို import

## Playlist pack format (`.rkpack`)

`.rkpack` သည် **ZIP_STORED** (uncompressed) ZIP ဖြစ်ပြီး desktop backup format
နဲ့လည်း တိုက်ရိုက် compatible ဖြစ်ပါတယ် (“Rhythmokie backup” နဲ့လည်း
restore လုပ်နိုင်တယ်)။

- Top-level `manifest.json`:
  - `format: "rhythmokie-backup"`, `version: 1`, `songs: [...]` (desktop backup fields)
  - extra `player` object —
    - `format: "rhythmokie-playlist"`, `version: 1`
    - `playlist: {name, created_at}`
    - `songs: [{id, title, audio, tracks, stems, default_mode, duration, key,
      bpm, chords, lyrics, separation_mode, practice_ready}]`
- Songs folder ထဲက audio files၊ mode tracks (`vocal_on_rhythm_on`,
  `vocal_off_rhythm_on`, `vocal_on_rhythm_off`, `vocal_off_rhythm_off`),
  stems၊ `chords.json`/`lyrics.json`/`practice.json` တွေ ပါဝင်ပါတယ်။
- Pack ထဲက WAV playback tracks/stems တွေကို export/send ချိန်မှာ lossless FLAC
  (`.flac`, PCM 24-bit) အဖြစ် FFmpeg နဲ့ ပြောင်းပြီး `manifest.json`၊ `player`
  နဲ့ `practice.json` ထဲက paths တွေကို `.flac` ဖြစ်အောင် rewrite လုပ်ပါတယ်။
  Desktop library ထဲက မူရင်း WAV files တွေက မပြောင်းလဲပါဘူး။
- `ZIP_STORED` ကို ရွေးရတဲ့ အကြောင်းရင်း — LAN ပေါ်မှာ decompress မလိုဘဲ
  အမြန်ပို့နိုင်ခြင်းနဲ့ iPad က external ZIP library မလိုဘဲ minimalist
  stored-ZIP reader (`StoredZipArchive`) နဲ့ ဖတ်နိုင်ခြင်း။

## RKSHARE/1 protocol

stdlib-only ဖြစ်ပြီး iOS ဘက်က `ShareReceiver.swift` က အတူတူ wire format ကို
implement လုပ်ထားပါတယ်။

### Discovery

- UDP broadcast port **47831** (default; busy ရင် ephemeral fallback)
- Probe JSON: `{"service":"rhythmokie","protocol":"rkshare","version":1,
  "type":"discover","id":"<probe-id>","name":"<sender>"}`
- Device reply JSON: `{"service":"rhythmokie","protocol":"rkshare",
  "protocol_label":"RKSHARE/1","version":1,"type":"device","id":"<device-id>",
  "name":"...","platform":"ios|desktop-linux|...","tcp_port":47830,
  "discovery_port":47831,"ip":"192.168.x.x","playlists":N}`
- Self replies (`id == probe_id`) ကို ပယ်ပါတယ်။ Broadcast block ဖြစ်နေရင်
  desktop က local subnet ရဲ့ TCP 47830 ကိုလည်း probe scan လုပ်နိုင်ပါတယ်။

### TCP transfer

- TCP service port **47830** (default; busy ရင် ephemeral fallback)
- Connection handshake: magic `RHYTHMOKIE-SHARE/1\n`
- Frame format: 4-byte big-endian payload length + 1-byte type + payload
  - `1` = JSON
  - `2` = binary chunk (1 MiB)
  - `3` = end of file
- Flow:
  1. Sender → offer JSON (`type:"offer"`, `protocol:"rkshare"`, `version:1`,
     `playlist`, `filename`, `size`, `sha256`, `sender`)
  2. Receiver → `{"type":"accept","ok":true}` (သို့မဟုတ် error)
  3. Sender → binary chunk frames … end frame
  4. Receiver က size + SHA-256 verify လုပ်ပြီး temporary `.rkpack` ကို
     restore callback ဆီပေး
  5. Receiver → `{"type":"result","ok":true,"songs":[...],"playlist":"..."}`
- Limits — frame payload 8 MiB, pack 8 GiB; receiver socket timeout 120 s
- TCP destination တစ်ခုကို ညွှန်းထားတဲ့ `discover` JSON ကိုလည်း လက်ခံပြီး
  device info ပြန်ပေးပါတယ် (UDP broadcast မရတဲ့ network တွေအတွက်)
- Wrong magic/offer/checksum/path traversal ကို error reply နဲ့ ပယ်ပါတယ်။
  Backup restore က unsafe ZIP paths တွေကို `_safe_member`/`safeRelativePath`
  နဲ့ စစ်ပါတယ်။

## အသုံးပြုပုံ

1. Desktop မှာ သီချင်းတွေကို `Local audio tools`/YouTube queue နဲ့ prepare/separate လုပ်ပါ
2. Desktop `Share` tab နဲ့ iPad `Share` tab နှစ်ခုလုံး WiFi receiver ON ထားပါ
3. Desktop က `Scan WiFi` နှိပ်ပြီး iPad ကို ရွေးပါ
4. Songs ရွေးပြီး (default က **Select all** checked) `Send to device` နှိပ်ပါ →
   iPad `Playlists` ထဲ install ဖြစ်သွားပါမယ်
5. iPad `Player` မှာ vocals/rhythm mode toggle၊ lyric/chord ကြည့်ပြီး ဖွင့်နိုင်ပါတယ်
6. Desktop တစ်ခုက တခြား desktop ဆီ pack ပို့ရင်လည်း Share tab receiver က
   `restore_backup` နဲ့ ပြန်ထည့်ပေးပါတယ် — separation model ပြန် run စရာ မလို

## Phases / Status

- **Phase 1 (ပြီး)** — desktop `share.py` (pack export + RKSHARE/1 + UDP/TCP
  discovery + ShareService)၊ `ui/share_tab.py` နဲ့ MainWindow integration၊
  `backup.write_archive`/`Library.export_playlist`၊ desktop Share tests
- **Phase 2 (ပြီး)** — iPad app ကို model-free player အဖြစ် rewrite:
  Playlists/Player/Share/Settings tabs၊ stored-ZIP reader၊ pack parser၊
  RKSHARE/1 receiver၊ mode switching preserving position၊ lyrics/chords/stems UI၊
  Spleeter/ONNX/models/scripts အားလုံး ဖြုတ်
- **Phase 3 (Mac ပေါ်မှာ လုပ်ရန်)** — Xcode build/test/sign/archive၊ iPadOS 17
  device နှစ်လုံးပေါ် local network permission + RKSHARE transfer smoke test၊
  TestFlight/App Store upload (`scripts/build_ios.py` က git tag ပါတဲ့
  `Rhythmokie-iOS-<tag>-arm64.xcarchive`/`.ipa` ထုတ်ပေးပါတယ်)

## TestFlight

- Model-free player ဖြစ်လို့ YouTube downloader/DRM circumvention မပါဝင်ပါ —
  App Store-safe ပိုဖြစ်ပါတယ်
- `Info.plist` မှာ `ITSAppUsesNonExemptEncryption = false` နဲ့
  `NSLocalNetworkUsageDescription` ထည့်ထားပါတယ်
- Apple Developer Program (paid) + App Store Connect app record လိုပါတယ်
- Mac ပေါ်မှာ repository root ကနေ `python3 scripts/build_ios.py --team-id <TEAM> --method app-store-connect`
  run ပြီး `build/Rhythmokie-iOS-<tag>-arm64.ipa` ကို Transporter/App Store Connect ကနေ
  upload လုပ်နိုင်ပါတယ် (သို့မဟုတ် Xcode → Any iOS Device (arm64) → Archive → Organizer →
  Distribute App → App Store Connect → Upload)
- Internal testers — team members; Beta App Review မလိုပါ
- External testers — link ဖိတ်နိုင်ပြီး Beta App Review စစ်ပါတယ်
- Build တစ်ခုချင်း **90 days** သက်တမ်းရှိပါတယ်

## Linux မှာ မစစ်နိုင်သေးတာများ

Linux workspace မှာ Swift/Xcode toolchain မရှိလို့ project ကို compile, sign,
archive, simulator/device run မလုပ်နိုင်ပါဘူး။ `tests/test_apple_scaffold.py` က
project structure, tabs, plist, manifest keys, protocol constants, scheme နဲ့
icon ကို စစ်ပေးပြီး `tests/test_ios_build.py` က versioned archive/IPA naming နဲ့
xcodebuild wiring ကို စစ်ပါတယ်။ `tests/test_share.py` က desktop pack/protocol ကို
စစ်ပါတယ်။ Mac build နည်းကို [`apple/README.md`](../apple/README.md) မှာ ကြည့်ပါ။
