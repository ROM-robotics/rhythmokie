# Android Client App (Kotlin) — Rhythmokie WiFi Stream

`android_client_app/` ထဲမှာ Rhythmokie desktop app ရဲ့ **WiFi Stream** ကို ဖမ်းယူပြီး
lyrics/chords ကို real time ပြပေးတဲ့ **Kotlin native Android client** ကို ထည့်ထားပါတယ်။

## လုပ်ဆောင်ချက်များ

- **QR Scanner** — `zxing-android-embedded` နဲ့ phone camera ကနေ desktop tab ရဲ့ QR ကို scan
  - **Portrait-only** — ဖုန်းကို ထောင်ပြီးပဲ scan လုပ်ရပါမယ်
  - Camera preview ကို screen အပြည့်မလုပ်ဘဲ အလယ်မှာ သေးငယ်တဲ့ square card အနေနဲ့ ပြထားပါတယ်
- App launcher icon (legacy PNG + adaptive icon) ပါပါတယ် — desktop နဲ့ တူညီတဲ့
  canonical `.rom_docker/rhythmokie.svg` ကနေ `python3 scripts/sync_icons.py` နဲ့
  `mipmap-*/ic_launcher.png` တွေကို generate ပြီး adaptive foreground/background က
  အဲဒီ artwork/colors ကို သုံးပါတယ်
- Connect screen ရဲ့ လမ်းညွှန်စာသားကို မြန်မာလိုရေးထားပါတယ်
- **Manual URL fallback** — camera မရှိရင် သို့မဟုတ် permission ငြင်းထားရင်
  `http://<ip>:<port>/connect?protocol=http-sse` ကို ကိုယ်တိုင်ထည့်နိုင်
- **HTTP + SSE client**
  - `/connect` manifest စစ်ဆေး
  - `/events` Server-Sent Events (`event: state`, `data: JSON`) ကို subscribe
  - disconnect ဖြစ်ရင် 1s → 2s → 4s → 5s backoff နဲ့ အလိုအလျောက် reconnect
- **Real-time UI**
  - သီချင်း title, key, BPM, model
  - Playing/Paused နဲ့ လက်ရှိအချိန် / စုစုပေါင်းအချိန်
  - လက်ရှိ chord ကို အကြီးပြ
  - လက်ရှိ lyric line
  - lyrics အားလုံးနဲ့ တစ်ကြောင်းချင်းစီရဲ့ chord များ
  - active lyric line highlight နဲ့ auto-scroll
  - Vocal/Rhythm/model/device mix state
- **Keep screen on** — သီချင်းဖွင့်နေစဉ် screen မပိတ်အောင်
- **Disconnect** — scanner screen ကို ပြန်သွား
- Audio ကို မပို့ပါ၊ lyrics/chords/playback state ကိုသာ local WiFi ပေါ်မှာ ပို့ပါတယ်။

## Desktop နဲ့ ချိတ်ဆက်ပုံ

1. Rhythmokie desktop app ဖွင့်ပါ။
2. **WiFi Stream** tab ကို ဖွင့်ပါ — stream က default ON၊ default port က `8765` ပါ။
3. Phone နဲ့ computer က တူညီတဲ့ WiFi/LAN ပေါ်မှာ ရှိပါစေ။
4. Android app ဖွင့်ပြီး **Scan WiFi Stream QR** ကိုနှိပ်ကာ QR ကို scan ပါ။
   Camera permission မရရင် URL ကို manual ထည့်ပြီး **Connect** နှိပ်ပါ။
5. Desktop မှာ သီချင်းဖွင့်ရင် phone မှာ current chord, current line နဲ့ lyrics highlight
   တို့ကို real time တွေ့ရပါမယ်။

QR payload ပုံစံ—

```text
http://<computer-ip>:<port>/connect?protocol=http-sse
```

## Project structure

```text
android_client_app/
  build.gradle.kts
  settings.gradle.kts
  gradle.properties
  gradlew
  gradle/wrapper/
  app/
    build.gradle.kts
    src/main/
      AndroidManifest.xml
      java/com/romrobotics/rhythmokie/client/
        MainActivity.kt      QR scan, connect UI, lyrics/chord rendering
        PortraitCaptureActivity.kt  Portrait-only compact QR preview
        StreamClient.kt      /connect + /events SSE client and reconnect loop
        StreamEndpoint.kt    QR/URL parsing
        PlaybackState.kt     state JSON model and parser
      res/
        layout/activity_main.xml
        values/colors.xml, themes.xml, strings.xml
        drawable/bg_*.xml, ic_launcher_foreground.xml
        mipmap-*/ic_launcher.png, mipmap-anydpi-v26/ic_launcher*.xml
        xml/network_security_config.xml
  scripts/build_debug_apk.sh
  README.md
```

## Builder image စစ်ဆေးမှု

`romrobotics/android_app_builder:ubuntu22.04` ထဲမှာ—

- OpenJDK `25.0.4.1`
- Android SDK platforms: `34`, `35`, `36`, `37.0`
- Build-tools: `36.0.0`
- Flutter `3.50.1` လည်း ပါဝင် (ဒီ project အတွက် Kotlin native ကိုသုံး)
- Gradle command/cache မပါသဖြင့် project ထဲမှာ Gradle wrapper `9.9.4` ထည့်ထားပြီး
  Android Gradle Plugin `9.5.3` (AGP built-in Kotlin) ကို သုံးထားပါတယ်။

## Debug APK build လုပ်နည်း

```bash
cd android_client_app
chmod +x scripts/build_debug_apk.sh
./scripts/build_debug_apk.sh
```

Script က—

- `romrobotics/android_app_builder:ubuntu22.04` image ကို သုံး
- Gradle/Android cache ကို `.build-cache/` (ignored) ထဲ သိမ်း
- ပထမ build အတွက် `--network host` နဲ့ Gradle/dependency download လုပ်
- `./gradlew --no-daemon assembleDebug` run
- APK ကို `android_client_app/build/RhythmokieClient-debug.apk` ကို copy

Cache ဖြည့်ပြီးသားဆိုရင် network ပိတ်ပြီး စမ်းနိုင်ပါတယ်—

```bash
ANDROID_BUILD_NETWORK=none ./scripts/build_debug_apk.sh
```

## Debug APK အချက်အလက်

```text
android_client_app/build/RhythmokieClient-debug.apk
```

- Package: `com.romrobotics.rhythmokie.client`
- Version: `1.0` (versionCode `1`)
- minSdk: `24`
- compileSdk / targetSdk: `36`
- Permissions: `INTERNET`, `CAMERA`
- Debug signing: APK Signature Scheme v2 verified
- Size: ~3.9 MB
- `android_client_app/.gitignore` က `build/RhythmokieClient-debug.apk` ကို ignore မလုပ်ဘဲ
  trackable ထားပါတယ်; build reports/cache တွေကိုသာ ignore လုပ်ပါတယ်

Install လုပ်ရန်—

```bash
adb install -r android_client_app/build/RhythmokieClient-debug.apk
```

## ပြဿနာဖြေရှင်းခြင်း

- **Connect မဖြစ်ရင်** — phone နဲ့ computer တူညီတဲ့ WiFi/LAN ပေါ်ရှိရမယ်။ Computer
  firewall မှာ TCP `8765` (သို့မဟုတ် ပြောင်းထားတဲ့ port) ကို ဖွင့်ပါ။
- **QR scan ရပေမဲ့ connect မဖြစ်ရင်** — Desktop WiFi Stream tab မှာ `ON` ဖြစ်ကြောင်းနဲ့
  ပြထားတဲ့ IP က `0.0.0.0`/`127.0.0.1` မဟုတ်ဘဲ computer ရဲ့ LAN IP ဖြစ်ကြောင်း စစ်ပါ။
- **Camera မရရင်** — Android app settings မှာ Camera permission ပေးပါ သို့မဟုတ် manual URL သုံးပါ။
- **Stream ပြတ်သွားရင်** — Badge မှာ `RETRY` ပြပြီး app က အလိုအလျောက် ပြန်ချိတ်ပါတယ်။
- **HTTP ပိတ်ခံရရင်** — App က local network HTTP အတွက် `usesCleartextTraffic` နဲ့
  network security config ကို ဖွင့်ထားပါတယ်။
- **Debug APK သာ ဖြစ်ပါတယ်** — release signing / Play Store package မပါသေးပါ။

## Limitations / နောက်ထပ်ထည့်နိုင်မယ့်အချက်များ

- Dense songs တွေအတွက် chord နဲ့ lyric ကို ပိုတိကျတဲ့ column alignment လုပ်ခြင်း
- Landscape performance mode နဲ့ font-size control
- Reconnect လုပ်နေစဉ် manual retry button
- Myanmar/English UI localization
- Release signing နဲ့ versioned distribution
