# iOS/iPad app တည်ဆောက်နည်း

## လက်ရှိအခြေအနေ

ဒီ repository မှာ iOS/iPad app target သို့မဟုတ် Xcode project မရှိသေးပါ။ လက်ရှိ app က
Python/PySide6 desktop app ဖြစ်ပြီး Linux AppImage နဲ့ Windows portable build ကိုပဲ
ထောက်ပံ့ပါတယ်။ ဒါကြောင့် လက်ရှိ source ကနေ `.ipa` ကို တိုက်ရိုက် build လုပ်နိုင်မှာ
မဟုတ်ပါ။ Linux Docker သို့မဟုတ် Windows build script တွေကို iOS/iPad အတွက်
မသုံးပါနဲ့။

iPad client app ကို နောက်မှ ထည့်မယ်ဆိုရင် server app ရဲ့ IP/port ကို ချိတ်ဆက်ပြီး
lyrics/chords နဲ့ animated playing window ကို ပြဖို့ လိုအပ်ပါတယ်။ AI separation နဲ့
user data တွေက desktop/server စက်ပေါ်မှာပဲ ဆက်ရှိသင့်ပါတယ်။

## လိုအပ်မယ့် ပတ်ဝန်းကျင်

iOS/iPad build ကို macOS စက်ပေါ်မှာပဲ လုပ်ရပါမယ်။

- macOS 15 သို့မဟုတ် အသစ်
- Xcode နဲ့ command line tools (`xcode-select --install`)
- Apple Developer account နဲ့ signing team/provisioning profile
- iPadOS deployment target ကို project ရဲ့ minimum version နဲ့ ချိန်ညှိပါ
- Qt-based client ဖြစ်ရင် iOS kit ပါတဲ့ Qt SDK ကို macOS ပေါ်မှာ install ပါ

## ထည့်ထားရမယ့် နေရာများ

နောက် iOS/iPad target ထည့်တဲ့အခါ repository root မှာ—

- `ios_build/` — Xcode project/workspace၊ scripts နဲ့ download/cache files
- `build/ios/` — archive နဲ့ `.ipa` output
- `scripts/` — native build ကို run ပေးမယ့် helper script (ရှိရင်)

ဆိုပြီး ထားပါ။ Build outputs နဲ့ signing secrets တွေကို repository ထဲ commit မလုပ်ပါနဲ့။

## Build လုပ်မယ့် အစဉ်အလာ

Xcode project/scheme ကို ထည့်ပြီးနောက် repository root မှာ အောက်ပါအတိုင်း archive
လုပ်နိုင်ပါတယ်။ Project အမည်နဲ့ scheme ကို အမှန်တကယ်ရှိတဲ့ target အတိုင်း ပြောင်းပါ။

```bash
cd ~/Desktop/Git/rhythmokie
xcodebuild -version
xcodebuild -project ios_build/Rhythmokie.xcodeproj \
  -scheme Rhythmokie \
  -configuration Release \
  -sdk iphoneos \
  -destination 'generic/platform=iOS' \
  -archivePath build/ios/Rhythmokie.xcarchive \
  archive
```

Archive ပြီးရင် ExportOptions.plist နဲ့ `.ipa` ထုတ်ပါ။

```bash
cd ~/Desktop/Git/rhythmokie
xcodebuild -exportArchive \
  -archivePath build/ios/Rhythmokie.xcarchive \
  -exportOptionsPlist ios_build/ExportOptions.plist \
  -exportPath build/ios/ipa
```

Output က `build/ios/ipa/*.ipa` ဖြစ်ပါတယ်။ Signing မလုပ်ထားရင် simulator build နဲ့
UI/connection ကိုပဲ စမ်းနိုင်ပြီး စစ်မှန်တဲ့ iPad စက်ပေါ်တင်ဖို့ Apple Developer
signing လိုပါတယ်။

## စစ်ဆေးရန်

- iPad simulator သို့မဟုတ် စစ်မှန်တဲ့ iPad ပေါ်မှာ app ဖွင့်ပြီး server IP/port ချိတ်ဆက်မှုကို
  စမ်းပါ။
- Lyrics/chords window နဲ့ animated playback ကို portrait/landscape နှစ်မျိုးလုံးမှာ
  စမ်းပါ။
- User library၊ lyrics/chords နဲ့ model weights တွေ app bundle ထဲ မပါဝင်ကြောင်း စစ်ပါ။

Linux build အတွက် [02_how_to_build_app.md](02_how_to_build_app.md) နဲ့ Windows build အတွက်
[03_how_to_build_window_app.md](03_how_to_build_window_app.md) ကို ကြည့်ပါ။

References:
- [Xcode build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference)
- [xcodebuild archive and export](https://developer.apple.com/documentation/xcode/preparing-your-app-for-distribution)
- [Apple Developer signing](https://developer.apple.com/support/code-signing/)
- [Qt for iOS](https://doc.qt.io/qt-6/ios.html)
