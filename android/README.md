# Ozix Spatial Audio — Android 10+ (API 29+)

Targets **Android 10 (API 29) and newer** (`minSdk = 29`, `compileSdk = 35`, `arm64-v8a` with NEON + `x86_64`).

## Features
- **System EQ (`DynamicsProcessing`, Poweramp-style):** Applies 10-band EQ + THX 2.0.1.21 curves + Auto Headroom + Limiter across apps (including DRM-protected players).
  - Attempts global mix (`session 0`), listens to `ACTION_OPEN_AUDIO_EFFECT_CONTROL_SESSION`, and supports **Advanced Player Tracking** via `dumpsys audio` when granted `DUMP`:
    ```sh
    adb shell pm grant com.ozix.spatial android.permission.DUMP
    ```
  - Verified live attached to YouTube (`AudioFlinger`) on Android 16 (MEIZU 21 Note).
- **In-App Media3 Player (`Play WAV / FLAC`):** Plays stereo, 5.1, and 7.1 files through `native/ozix-dsp` (16×16,384-tap THX Hammerhead V3 FIR). Includes a linear resampler so `44.1 kHz` files are processed at `48 kHz`.
- **`AudioPlaybackCapture` (`Capture System`):** Android 10+ foreground service (`mediaProjection|mediaPlayback`) with DRM silence detection (>3 s warning).
- **USB Audio Auto-Launch:** Matches any USB Audio Class (`class="1" subclass="1"`) headset/DAC dynamically (no hardcoded vendor/product IDs).
- **Dynamic Routing:** `AudioDeviceMonitor` tracks USB DAC / 3.5 mm / Bluetooth / built-in speaker and auto-bypasses DSP on built-in speakers (synced across Oboe and Media3).
- **Battery Optimization:** `skip_silent_channels` skips 6/8 FFT convolvers on stereo input (75% fewer channel blocks), plus ARM64 NEON SIMD complex MAC.
- **Retro Razer-Green UI:** Neobrutalist cream paper (`#FFFBF1`) with Razer green (`#44D62C`), hard offset shadows, custom `RetroSwitch` / `RetroSlider` controls, and bundled fonts (`American Captain`, `Space Grotesk`, `Space Mono`).

## Android 10 Compatibility Notes
- `minSdk = 29` satisfies `AudioPlaybackCaptureConfiguration` (API 29+), `DynamicsProcessing` (API 28+), Oboe/AAudio (API 27+), `AudioDeviceCallback` (API 23+), and `FontVariation.Settings` (API 26+).
- `PlaybackCaptureService` guards API 33+ `getParcelableExtra` cleanly.
- `POST_NOTIFICATIONS` (API 33+) is ignored safely on Android 10.
- `android:windowLightStatusBar` / `android:windowLightNavigationBar` are supported on API 23+/27+.
- Note: `american_captain.ttf` is licensed for **personal use**.

## Build & Install
```sh
cd android
gradle assembleDebug --no-daemon
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell pm grant com.ozix.spatial android.permission.DUMP
```

Standalone Phase 1 DSP tests on Linux:
```sh
cmake -S native/ozix-dsp -B native/ozix-dsp/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build native/ozix-dsp/build
ctest --test-dir native/ozix-dsp/build --output-on-failure
```
