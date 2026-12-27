# Rhythmokie Android Client

Native **Kotlin** Android client for the Rhythmokie desktop **WiFi Stream** feature.
It scans the desktop QR code, connects over the local WiFi/LAN, and displays
lyrics, chords and playback state in real time.

## Features

- QR scanner using `zxing-android-embedded` with runtime camera permission
- **Portrait-only compact QR scanner**: the phone stays upright and the camera
  preview is a small centered square instead of a full-screen viewfinder
- Rhythmokie launcher icon (legacy PNG mipmaps + adaptive icon for Android 8+),
  sharing the same artwork as desktop/iOS from `.rom_docker/rhythmokie.svg`
  (regenerate with `python3 scripts/sync_icons.py`)
- Manual stream URL fallback if camera permission is denied or the QR code is unavailable
- Reads `/connect` manifest and subscribes to `/events` (HTTP + Server-Sent Events JSON)
- Real-time UI:
  - song title, key, BPM and separation model
  - playing/paused state and current playback time
  - large current chord
  - current lyric line
  - full lyrics with chord labels per line
  - active lyric line highlight and auto-scroll
  - mix info (Vocal/Rhythm/model/device)
- Automatic reconnect with exponential backoff (1s → 2s → 4s → 5s max)
- Cleartext HTTP allowed for local network URLs
- Keeps the screen awake while connected
- Disconnect button returns to the scanner screen
- Last manual URL is saved for convenience

> No audio is streamed or uploaded. Only lyrics, chords, time and playback/mix state
> are sent from the desktop app over the local network.

## Connection protocol

The desktop **WiFi Stream** tab (default ON, default port `8765`) displays a QR code
whose payload is:

```text
http://<computer-ip>:<port>/connect?protocol=http-sse
```

Client flow:

1. Scan QR (or enter the URL manually).
2. Parse and validate `http://` or `https://` URL and optional `protocol=http-sse`.
3. `GET /connect?protocol=http-sse` to validate the stream manifest.
4. Open `GET /events` as an SSE stream:
   - `event: state`
   - `data: {JSON}`
   - `: keepalive` comments are ignored
5. Parse each state JSON and update the UI on the main thread.

The server sends an initial state immediately and pushes updates whenever the desktop
playback position, current lyric/chord or mix changes. If the connection drops, the
client reconnects automatically.

### State JSON fields used by the client

```json
{
  "service": "rhythmokie",
  "type": "playback_state",
  "protocol": "http-sse",
  "sequence": 12,
  "title": "Song title",
  "song_id": "aaaaaaaaaaa",
  "playing": true,
  "position_ms": 12500,
  "duration_ms": 180000,
  "position_seconds": 12.5,
  "duration_seconds": 180.0,
  "key": "C Major",
  "bpm": 120,
  "separation_mode": "spleeter-2stems",
  "lyrics": {
    "status": "imported",
    "source_url": "",
    "text": "First line\nSecond line",
    "timing": "estimated",
    "lines": [
      {"text": "First line", "start": 0.0, "end": 5.0},
      {"text": "Second line", "start": 5.0, "end": 10.0}
    ],
    "events": [
      {"line": 0, "offset": 0, "label": "C", "start": 0.0, "end": 5.0},
      {"line": 1, "offset": 0, "label": "Am", "start": 5.0, "end": 10.0}
    ]
  },
  "chords": [
    {"start": 0.0, "end": 5.0, "label": "C", "confidence": 0.9}
  ],
  "current": {
    "line_index": 0,
    "line": "First line",
    "sheet_chord": "C",
    "ai_chord": "C",
    "chord": "C"
  },
  "mix": {
    "vocal_on": false,
    "rhythm_on": true,
    "track": "",
    "model": "spleeter-2stems",
    "device": "cpu"
  }
}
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
        MainActivity.kt      UI, QR permission/scan flow and lyric/chord rendering
        PortraitCaptureActivity.kt  Portrait-only compact QR camera preview
        StreamClient.kt      HTTP manifest + SSE stream client and reconnect loop
        StreamEndpoint.kt    QR/URL parsing and validation
        PlaybackState.kt     JSON state model and parser
      res/
        layout/activity_main.xml
        values/colors.xml, themes.xml, strings.xml
        drawable/bg_*.xml, ic_launcher_foreground.xml
        mipmap-*/ic_launcher.png, mipmap-anydpi-v26/ic_launcher*.xml
        xml/network_security_config.xml
  scripts/build_debug_apk.sh
```

## Build

### Builder image

Uses:

```text
romrobotics/android_app_builder:ubuntu22.04
```

Inspected image contents at build time:

- OpenJDK 25.0.4.1
- Android SDK platforms 34, 35, 36, 37.0
- Build-tools 36.0.0
- Gradle wrapper 9.9.4 + Android Gradle Plugin 9.5.3 (AGP built-in Kotlin)

### Command

```bash
cd android_client_app
chmod +x scripts/build_debug_apk.sh
./scripts/build_debug_apk.sh
```

The script:

- mounts the project at `/workspace`
- stores Gradle/Android caches in ignored `.build-cache/`
- uses `--network host` by default so the first build can download Gradle/dependencies
- runs `./gradlew --no-daemon assembleDebug`
- copies the APK to `android_client_app/build/RhythmokieClient-debug.apk`

After the cache is populated, a network-disabled build can be tried with:

```bash
ANDROID_BUILD_NETWORK=none ./scripts/build_debug_apk.sh
```

## Debug APK

```text
android_client_app/build/RhythmokieClient-debug.apk
```

- Package: `com.romrobotics.rhythmokie.client`
- Version: `1.0` (versionCode `1`)
- minSdk: `24`
- compileSdk / targetSdk: `36`
- Permissions: `INTERNET`, `CAMERA`
- Signed with Android debug key (APK Signature Scheme v2)
- Size: approximately 3.9 MB
- `build/RhythmokieClient-debug.apk` is intentionally kept trackable by `.gitignore`

Install on a connected Android device:

```bash
adb install -r android_client_app/build/RhythmokieClient-debug.apk
```

## Usage

1. Open Rhythmokie desktop app.
2. Open **WiFi Stream** tab (stream is ON by default, default port `8765`).
3. Make sure the Android phone and computer are on the same WiFi/LAN.
4. Open Rhythmokie Client on the phone.
5. Tap **Scan WiFi Stream QR** and scan the QR code in the desktop tab.
   - If camera permission was denied, enter `http://<ip>:<port>/connect?protocol=http-sse`
     manually and tap **Connect**.
6. Play a song on the desktop app. The phone shows current chord, current lyric line,
   playback time and highlighted lyrics in real time.
7. Tap **Disconnect** to return to the scanner screen.

## Troubleshooting

- **Cannot connect:** Phone and computer must be on the same WiFi/LAN. Allow TCP port
  `8765` (or the changed port) through the computer firewall.
- **QR scans but connection fails:** Confirm the desktop WiFi Stream tab shows `ON` and
  the displayed IP is the computer's LAN IP, not `0.0.0.0` or `127.0.0.1`.
- **Camera blocked:** Grant camera permission in Android app settings, or use manual URL.
- **Stream stops:** The client shows `RETRY` and reconnects automatically with backoff.
- **HTTP blocked:** The app uses cleartext HTTP only for local network stream URLs and
  enables `usesCleartextTraffic` plus a network security config for this purpose.
- **Debug APK only:** Release signing/Play Store packaging is not included.

## Limitations / future improvements

- Render not only the active line but also upcoming chords in a more compact chord-sheet
  layout for dense songs
- Optional landscape performance mode and font-size control
- Optional manual retry button while reconnecting
- Optional Arabic/Myanmar UI localization
- Release build signing and versioning for distribution
