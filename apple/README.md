# Rhythmokie iPad Player (SwiftUI) — Model-free

`apple/` ထဲမှာ Rhythmokie ရဲ့ **model-free iPad player app** အတွက် Xcode project
နဲ့ SwiftUI source ဖိုင်တွေ ရှိပါတယ်။ iPad ပေါ်မှာ audio separation model
(Spleeter/ONNX) မလုပ်တော့ပါဘူး။ Desktop (Windows/Linux) app က audio ကို
ခွဲထုတ်ပြီး lyrics/chords/practice files တွေကို playlist pack (`.rkpack`)
အဖြစ် export လုပ်ကာ တူညီတဲ့ WiFi ပေါ်က iPad ဆီ **RKSHARE/1** protocol နဲ့
ပို့ပေးပါတယ်။ iPad က လက်ခံရရှိတဲ့ pack ကို playlist အဖြစ် install လုပ်ပြီး
pre-rendered tracks/stems/lyrics/chords တွေကို ဖွင့်ပေးပါတယ်။

## လက်ရှိ Status

**ပြီးသား model-free player:**

- `RhythmokiePad.xcodeproj` — iPad only (`TARGETED_DEVICE_FAMILY = 2`),
  deployment target **iPadOS 17.0**, shared scheme, app + unit test target
- SwiftUI tabs — **Playlists**, **Player**, **Share**, **Settings**
  - `Playlists` — receive/import လုပ်ထားတဲ့ playlists နဲ့ songs စာရင်း၊ pack/raw
    audio import၊ ဖျက်ခြင်း
  - `Player` — playback (play/pause/stop/seek)၊ **Vocals / Rhythm** mode toggle
    (pre-rendered tracks ကို position/play state မပျက်ဘဲ ပြောင်း)၊ stem
    audition၊ current chord strip၊ key/BPM နဲ့ timed lyrics highlight
  - `Share` — WiFi receiver on/off၊ device name၊ RKSHARE/1 status၊ `.rkpack`/ZIP
    ကို Files ကနေ import
  - `Settings` — audio route picker (AirPlay/Bluetooth)၊ volume၊ Left/Right/Both
    880 Hz channel test beep၊ About/version
- Local raw audio import (full-mix fallback playlist) နဲ့ Application Support
  ထဲ copy + `playlists.json`
- `AVAudioSession` playback configuration, background audio
  (`UIBackgroundModes: audio`), route change / interruption handling
- `AVAudioEngine` + `AVAudioPlayerNode` local playback
- **Stored-ZIP reader** (`StoredZipArchive`) — external dependency မလိုဘဲ
  desktop က `ZIP_STORED` နဲ့ရေးထားတဲ့ `.rkpack`/backup ZIP ကို ဖတ်ပြီး
  unsafe path တွေကို ပိတ်ပါတယ်
- **Playlist pack parser** — `manifest.json` ထဲက `player` section
  (`rhythmokie-playlist`, version 1) ကို ဖတ်ပြီး `Playlist`/`PlaylistSong`
  အဖြစ် ပြောင်းပါတယ်
- **RKSHARE/1 receiver** — UDP broadcast discovery port **47831** +
  TCP transfer port **47830**၊ magic `RHYTHMOKIE-SHARE/1\n`၊ length-prefixed
  JSON/binary frames၊ SHA-256 + byte-size verification၊ verify ပြီးမှ
  playlist အဖြစ် install
- Unit tests — beep channel isolation၊ stored ZIP reader၊ pack parser၊
  protocol constants parity

**iPad app ထဲ မပါတော့ပါ:**

- Spleeter models၊ ONNX Runtime bridge၊ on-device separation
- NVIDIA / XLANCE / CUDA / GPU Support Pack
- YouTube downloader (`yt-dlp`) နဲ့ FFmpeg/Python runtime
- Desktop ရဲ့ YouTube queue / Local audio tools / Audio Output dual routing /
  WiFi Stream / Support tabs (desktop-only features)
- `Audio Output` နဲ့ `About` သီးသန့် tab — `Settings` ထဲ ပေါင်းထည့်ထားပါတယ်

## လိုအပ်တာများ

- macOS + Xcode (iOS 17 SDK ပါရမယ်; Xcode 15/16+)
- iPadOS 17.0+ device — iPad Pro 12.9" 2nd gen (A10X, 4 GB) က iPadOS 17 အထိ၊
  iPad Pro 11" M4 က နောက်ဆုံး iPadOS အထိ run နိုင်ပါတယ်
- Device testing / TestFlight အတွက် Apple Developer Program account
- Desktop app (Windows/Linux) နဲ့ တူညီတဲ့ WiFi/LAN

> Linux ပေါ်မှာ iOS build/run မလုပ်နိုင်ပါဘူး။ ဒီ repo မှာ Swift source နဲ့
> Xcode project ကို ပြင်ဆင်ထားပြီး compile / run ကို Mac ပေါ်မှာ
> ပထမဆုံးလုပ်ရပါမယ်။

## စတင်ဖွင့်နည်း

Model download script မလိုတော့ပါဘူး (models မပါတော့ပါ)။

```bash
cd apple
open RhythmokiePad.xcodeproj
```

Xcode ထဲမှာ—

1. `RhythmokiePad` target → Signing & Capabilities → **Team** ရွေးပါ
2. လိုအပ်ရင် `PRODUCT_BUNDLE_IDENTIFIER` ကို ပြောင်းပါ
   (default: `com.romrobotics.rhythmokie.pad`)
3. Destination မှာ သင့် iPad ကိုရွေးပြီး Run ပါ
4. Tests အတွက် Product → Test (သို့မဟုတ် `Cmd+U`)
5. ပထမဆုံး run ရင် iPad က **Local Network** permission မေးပါလိမ့်မယ် —
   WiFi ကနေ playlist လက်ခံဖို့ Allow လုပ်ပါ

Command-line build နမူနာ (simulator သို့မဟုတ် signing ပြီးသား device အတွက်):

```bash
xcodebuild -project RhythmokiePad.xcodeproj \
  -scheme RhythmokiePad \
  -configuration Debug \
  -destination 'generic/platform=iOS Simulator' \
  build
```

Release archive/IPA ကို repository root ကနေ `scripts/build_ios.py` နဲ့ ထုတ်ပါ။
File အမည်တွေမှာ လက်ရှိ git tag (သို့မဟုတ် အနီးစပ်ဆုံး tag) ပါပါတယ် —

```bash
python3 scripts/build_ios.py --team-id YOUR_TEAM_ID --method development
# build/Rhythmokie-iOS-<tag>-arm64.xcarchive
# build/Rhythmokie-iOS-<tag>-arm64.ipa
```

`--method app-store-connect`၊ `--archive-only` နဲ့ `--output <folder>` ကိုလည်း
သုံးနိုင်ပါတယ်။

App icon (`AppIcon-1024.png`) ကို desktop နဲ့ တူညီတဲ့ `.rom_docker/rhythmokie.svg`
ကနေ `python3 scripts/sync_icons.py` နဲ့ generate ပါတယ်။ Icon ပြင်ရင် sync လုပ်ပြီး
IPA ကို ပြန် build ပါ။

## Desktop နဲ့ Share လုပ်နည်း

1. **Desktop app** မှာ သီချင်းတွေကို `Local audio tools` (သို့မဟုတ် YouTube
   queue) နဲ့ အရင် prepare/separate လုပ်ပါ
2. Desktop ရဲ့ **Share** tab ကို ဖွင့်ပါ (`Receive playlists on WiFi` ON)
3. iPad မှာ **Share** tab ကို ဖွင့်ပြီး `Receive playlists on WiFi` ON ထားပါ
4. Desktop Share tab မှာ `Scan WiFi` နှိပ်ပါ — iPad ကို RKSHARE/1 device
   အဖြစ် တွေ့ပါလိမ့်မယ်
5. ပို့လိုတဲ့ ready songs ကို အမှန်ခြစ်ပြီး `Send to device` နှိပ်ပါ
6. iPad က pack ကို SHA-256 စစ်ပြီး **Playlists** tab ထဲ playlist အဖြစ်
   install လုပ်ပါလိမ့်မယ်

Disk ကနေလည်း ပို့နိုင်ပါတယ် — Desktop က `Export pack…` နဲ့ `.rkpack`
ဖန်တီးပြီး iPad ရဲ့ **Share** tab → `Import .rkpack / ZIP playlist pack`
(သို့မဟုတ် Files app ကနေ) ဖွင့်နိုင်ပါတယ်။

### RKSHARE/1 protocol

- **Discovery**: UDP broadcast JSON `{"service":"rhythmokie","protocol":"rkshare",
  "version":1,"type":"discover",...}` on port **47831**; device reply has
  `type:"device"`, `id`, `name`, `platform`, `tcp_port`, `ip`, `playlists`
- **Transfer**: TCP port **47830** (fallback ephemeral port if busy); connection
  starts with magic `RHYTHMOKIE-SHARE/1\n`, then frames:
  4-byte big-endian payload length + 1-byte type (`1` JSON, `2` binary chunk,
  `3` end)
- **Offer/accept**: sender sends JSON offer with `size` + `sha256`; receiver
  replies `{"type":"accept","ok":true}`; sender streams 1 MiB chunks; receiver
  verifies size + SHA-256 and replies with restored song ids
- **Pack format**: `.rkpack` is an uncompressed (`ZIP_STORED`) ZIP that is also a
  desktop backup (`manifest.json` with `format: "rhythmokie-backup"`,
  `version: 1`) plus a top-level `player` section
  (`format: "rhythmokie-playlist"`, `version: 1`) containing playlist name and
  per-song `id/title/audio/tracks/stems/default_mode/duration/key/bpm/chords/
  lyrics/separation_mode/practice_ready`
- **Audio inside packs**: WAV tracks/stems are converted to lossless FLAC
  (`.flac`, PCM 24-bit) when exporting/sending, so the pack is much smaller while
  desktop libraries keep their original WAV files. `AVAudioFile` plays the FLAC
  files directly on iPadOS 17.
- **Why stored ZIP**: fast LAN transfer + iPad က external ZIP library မလိုဘဲ
  ကိုယ်ပိုင် stored-ZIP reader နဲ့ ဖတ်နိုင်ဖို့

## Project Structure

```text
apple/
  README.md
  RhythmokiePad.xcodeproj/
    project.pbxproj
    xcshareddata/xcschemes/RhythmokiePad.xcscheme
  RhythmokiePad/
    App/
      RhythmokiePadApp.swift
      AppModel.swift                # playlists/player/share state
      Playlist.swift                # Playlist/PlaylistSong/SongMode/library storage
    Features/
      RootTabView.swift             # Playlists / Player / Share / Settings
      Playlists/PlaylistsView.swift
      Player/PlayerView.swift
      Share/ShareView.swift
      Settings/SettingsView.swift
      Settings/RoutePickerView.swift
    Audio/
      AudioSessionController.swift
      PlaybackEngine.swift          # load with position/play-state preservation
      BeepGenerator.swift
    Transport/
      ZipArchive.swift              # stored-only ZIP reader + path safety
      PlaylistPack.swift            # player manifest parser + pack importer
      ShareReceiver.swift           # RKSHARE/1 UDP + TCP receiver
    Resources/
      Info.plist                    # NSLocalNetworkUsageDescription included
      Assets.xcassets/
  RhythmokiePadTests/
    BeepGeneratorTests.swift
    PlaylistPackTests.swift
    ShareProtocolTests.swift
```

## ကန့်သတ်ချက်များ

- iPad မှာ separation/analysis မလုပ်ပါ — songs တွေကို desktop မှာ အရင်
  prepare လုပ်ထားရပါမယ်
- Pack ထဲမှာ pre-rendered `tracks` 4 မျိုးနဲ့ `stems` ပါမှ practice mode/stem
  audition အပြည့်အဝ ရပါမယ်; raw audio import ကတော့ full-mix တစ်ခုတည်း
  ဖွင့်နိုင်ပါတယ်
- Local Network permission ကို user က ခွင့်ပြုမှ WiFi discovery/receive
  အလုပ်လုပ်ပါမယ်; router တစ်ခုတည်းပေါ်မှာ client isolation ပိတ်ထားရပါမယ်
- Desktop ရဲ့ dual audio output / WiFi Stream host စတဲ့ feature တွေကို iPad
  မှာ မထည့်ထားတော့ပါ (desktop-only)
- Linux မှာ Swift/Xcode compile မလုပ်ရသေးပါ — Mac ပေါ်မှာ ပထမဆုံး build/test
  လုပ်ရပါမယ်

## TestFlight နဲ့ ဖြန့်ဖြင့်နိုင်လား?

**ရပါတယ်။** Model-free player ဖြစ်လို့ YouTube downloader/DRM circumvention
မပါဝင်တဲ့အတွက် App Store review နဲ့ ပိုသင့်တော်ပါတယ်။ လိုအပ်တာက—

1. **Apple Developer Program** membership (paid) နဲ့ App Store Connect app record
2. Xcode မှာ Signing Team ရွေးပြီး **Any iOS Device (arm64)** destination နဲ့ Archive
3. Organizer → Distribute App → **App Store Connect** → Upload
4. App Store Connect → TestFlight မှာ build ကို testers ထံ ဖြန့်ခြင်း

- `Info.plist` ထဲမှာ `ITSAppUsesNonExemptEncryption = false` နဲ့
  `NSLocalNetworkUsageDescription` ထည့်ထားပါတယ်
- iPad Pro 12.9" 2nd gen (iPadOS 17) နဲ့ iPad Pro 11" M4 နှစ်လုံးလုံး
  deployment target 17.0 နဲ့ run နိုင်ပါတယ်
- TestFlight build တွေက **90 days** သက်တမ်းရှိပါတယ်
- ပထမဆုံး upload မလုပ်ခင် Mac ပေါ်မှာ compile/sign/archive လုပ်ရပါမယ်;
  လက်ရှိ source ကို Linux မှာ compile မလုပ်ရသေးပါ
