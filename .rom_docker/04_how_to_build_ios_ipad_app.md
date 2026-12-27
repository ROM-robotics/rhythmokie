# iPad player app တည်ဆောက်နည်း (SwiftUI, model-free)

## လက်ရှိအခြေအနေ

Rhythmokie ရဲ့ iPad app ကို [`apple/`](../apple/README.md) မှာ Xcode project
(`apple/RhythmokiePad.xcodeproj`) အနေနဲ့ ထည့်ထားပြီးပါပြီ။ အဲဒါက **model-free
player** ဖြစ်ပါတယ် — iPad ပေါ်မှာ separation model (Spleeter/ONNX)၊ YouTube
downloader၊ FFmpeg သို့မဟုတ် Python runtime မရှိပါ။

- Separation/analysis/models တွေကို desktop (Windows/Linux) app မှာပဲ run ပါတယ်
- Desktop ရဲ့ **Share** tab က ready songs ရဲ့ audio/tracks/stems/lyrics/chords/practice
  files တွေကို `.rkpack` playlist pack အဖြစ် export လုပ်ပြီး တူညီတဲ့ WiFi ပေါ်က
  iPad ဆီ **RKSHARE/1** protocol နဲ့ ပို့ပါတယ်
- iPad က pack ကို လက်ခံပြီး **Playlists** ထဲ install လုပ်ကာ pre-rendered
  tracks/stems/lyrics/chords တွေကို **Player** မှာ ဖွင့်ပါတယ်
- iPad tabs — **Playlists**, **Player**, **Share**, **Settings**
- Deployment target — **iPadOS 17.0**, iPad only (`TARGETED_DEVICE_FAMILY = 2`)

Linux Docker/Windows build scripts တွေက desktop app အတွက်သာ ဖြစ်ပြီး iPad app ကို
macOS/Xcode ပေါ်မှာပဲ build/sign/archive လုပ်နိုင်ပါတယ်။

## လိုအပ်တဲ့ ပတ်ဝန်းကျင်

- macOS + Xcode (iOS 17 SDK ပါရမယ်; Xcode 15/16+)
- Apple Developer Program account (signing/TestFlight အတွက်)
- iPadOS 17.0+ device — iPad Pro 12.9" 2nd gen (A10X, 4 GB) နဲ့ iPad Pro 11" M4
  နှစ်လုံးလုံး run နိုင်ပါတယ်
- Desktop app နဲ့ တူညီတဲ့ WiFi/LAN (RKSHARE/1 အတွက် TCP **47830**၊ UDP discovery
  **47831**)

## Xcode နဲ့ build/run/test

```bash
cd apple
open RhythmokiePad.xcodeproj
```

1. `RhythmokiePad` target → Signing & Capabilities → **Team** ရွေးပါ
2. လိုအပ်ရင် `PRODUCT_BUNDLE_IDENTIFIER` ကို ပြောင်းပါ
   (default: `com.romrobotics.rhythmokie.pad`)
3. Destination မှာ သင့် iPad ကိုရွေးပြီး Run ပါ
4. Tests အတွက် Product → Test (`Cmd+U`)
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

## Archive နဲ့ TestFlight upload

Repository root ကနေ `scripts/build_ios.py` ကို သုံးပါ။ Script က လက်ရှိ git tag
(HEAD မှာ tag မရှိရင် `git describe --tags --abbrev=0` ရဲ့ အနီးစပ်ဆုံး tag၊ tag
မရှိလုံးဝါ `pyproject.toml` version) ကို version အဖြစ်ယူပြီး archive နဲ့ IPA file
အမည်ထဲ ထည့်ပေးပါတယ် —

```bash
python3 scripts/build_ios.py --team-id YOUR_TEAM_ID --method development
# build/Rhythmokie-iOS-<tag>-arm64.xcarchive
# build/Rhythmokie-iOS-<tag>-arm64.ipa
```

- `<tag>` ဥပမာ — `v0.0.0` → `Rhythmokie-iOS-v0.0.0-arm64.xcarchive` နဲ့
  `Rhythmokie-iOS-v0.0.0-arm64.ipa`
- App Store Connect/TestFlight အတွက် `--method app-store-connect` သုံးပါ
- Archive ပဲလိုရင် `--archive-only`, output folder ပြောင်းလိုရင် `--output build`
  ထည့်ပါ
- Script က macOS + Xcode လိုအပ်ပါတယ်; Linux မှာ run မရပါ

## App icon

iPad app icon က `apple/RhythmokiePad/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png`
ဖြစ်ပြီး Apple လိုအပ်ချက်အရ opaque 1024×1024 RGB PNG ဖြစ်ပါတယ်။ အဲဒါကို
canonical `.rom_docker/rhythmokie.svg` ကနေ ဖြည့်ထားတဲ့ `#E8E9F4` နောက်ခံပေါ်မှာ
`python3 scripts/sync_icons.py` နဲ့ generate ပါတယ်။ Icon ပြင်ရင် sync လုပ်ပြီး
archive/IPA ကို ပြန် build ပါ။

Archive ပြီးရင် Xcode Organizer → Distribute App → **App Store Connect** → Upload
လုပ်နိုင်ပါတယ် (သို့မဟုတ် `--method app-store-connect` နဲ့ IPA ထုတ်ပြီး Transporter
ကနေ upload လုပ်ပါ)။ `Info.plist` မှာ `ITSAppUsesNonExemptEncryption = false` နဲ့
`NSLocalNetworkUsageDescription` ပါပြီးသားဖြစ်ပါတယ်။ TestFlight build တွေက
**90 days** သက်တမ်းရှိပါတယ်။

## စမ်းသပ်ရန် checklist

- Desktop app မှာ သီချင်းတွေကို prepare/separate လုပ်ပါ
- Desktop **Share** tab နဲ့ iPad **Share** tab နှစ်ခုလုံး WiFi receiver ON ထားပါ
- Desktop က `Scan WiFi` နှိပ်ပြီး iPad ကို ရွေးကာ songs ရွေးပြီး `Send to device`
  နှိပ်ပါ → iPad **Playlists** ထဲ playlist အဖြစ် install ဖြစ်သင့်ပါတယ်
- iPad **Player** မှာ Vocals/Rhythm mode toggle (position/play state မပျက်)၊
  chords/key/BPM နဲ့ lyrics highlight ကို စမ်းပါ
- Settings ထဲက audio route/volume/Left-Right beep နဲ့ background audio ကို စမ်းပါ
- `.rkpack` ကို Files ကနေ iPad **Share** → `Import .rkpack / ZIP playlist pack`
  နဲ့လည်း import စမ်းပါ
- `Info.plist`/bundle ထဲမှာ model files (`.onnx`) သို့မဟုတ် Spleeter/ONNX bridge
  မပါဝင်ကြောင်း စစ်ပါ

## စစ်ဆေးရန် (Linux workspace)

Linux မှာ Swift/Xcode toolchain မရှိလို့ compile/sign/archive/device test မလုပ်နိုင်ပါ။
`python3 -m pytest --noconftest tests/test_apple_scaffold.py tests/test_share.py` က
Xcode project structure၊ tabs၊ plist keys၊ protocol constants နဲ့ desktop pack/protocol
ကို စစ်ပေးပါတယ်။ Mac ပေါ်မှာ ပထမဆုံး `xcodebuild` build/test လုပ်ပြီး
[`apple/README.md`](../apple/README.md) ထဲက အသေးစိတ်ကို ကြည့်ပါ။

Linux build အတွက် [02_how_to_build_app.md](02_how_to_build_app.md) နဲ့ Windows build
အတွက် [03_how_to_build_window_app.md](03_how_to_build_window_app.md) ကို ကြည့်ပါ။
Protocol/details — [iPad player + desktop Share plan](../readme/11_ios_ipad_standalone_plan.md)။
