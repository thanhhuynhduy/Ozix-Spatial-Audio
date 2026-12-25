# Changelog

## Unreleased

### Repository cleanup
- Removed committed Linux package binaries from `dist/`; packages remain reproducible with `packaging/build_packages.py` and are ignored by Git.
- Removed unused package metadata and translation ordering from the runtime. The FIR convolver's fixed gain remains `1.0`.
- Updated setup, model, diagnostics, and troubleshooting documentation to reflect the current Hammerhead V3 IR and Qt interface.
- Replaced obsolete Qt interface test assumptions with coverage for the current tabs, presets, processing modes, and tray close behavior.

- Documented how to separate PipeWire deadline misses from gain-related crackle and how to balance preamp, virtual sink, and physical DAC levels.

### Android 10+ (`android/` & `native/ozix-dsp/`)
- **Phase 1 (`native/ozix-dsp`):** Extracted portable C++17 DSP core with standalone CMake build and unit tests (`ozix_dsp_tests`) reusing `teknik/source/ozix_limiter.c` and `ozix_music_limiter.c` directly via C shims. Verified exact parity against Python reference (`classic_headroom = -23.5 dB`, FFT convolver max error `8.25e-6`, 1 kHz EQ `6.0 dB`, limiter ceilings `0.95`/`0.92`, stereo skip ratio `0.75`, zero bypass leakage).
- **Phase 2 (Android MVP):** Built Kotlin + Jetpack Compose 3-tab app (`AUDIO`, `EQ`, `CALIBRATION`, `minSdk = 29`) with Media3 (`OzixAudioProcessor` + linear resampler for 44.1 kHz and other rates) and Google Oboe (AAudio 48 kHz `LowLatency`, `Shared`, lock-free SPSC ring buffer).
- **Phase 3 (`AudioPlaybackCapture`):** Added Android 10+ `PlaybackCaptureService` foreground service with DRM/silence detection warning.
- **Phase 4 (Optimization & Routing):** Added `skip_silent_channels` toggle, ARM64 NEON SIMD complex MAC intrinsics, `AudioDeviceMonitor` (USB DAC / 3.5 mm / Bluetooth / speaker auto-bypass synced across Oboe & Media3), and USB Audio Class (`1/1`) auto-launch.
- **System EQ (`DynamicsProcessing`):** Added Poweramp-style system-wide EQ with global `session 0` fallback, broadcast session tracking, and `DUMP`-based Advanced Player Tracking — verified live attached to YouTube (`AudioFlinger`) on Android 16 (MEIZU 21 Note).
- **UI/UX:** Added retro-print neobrutalist theme (cream paper `#FFFBF1`, Razer green `#44D62C`, hard offset shadows), Android 16 edge-to-edge `systemBarsPadding()`, custom `RetroSwitch` & `RetroSlider` faders (zero Material ripple), Ozix launcher icons (`mipmap-*`), and bundled fonts (`American Captain`, `Space Grotesk`, `Space Mono`).
- **Cleanup:** Removed unused `zero_buf_` field in `OzixEngine` and updated `.gitignore` for CMake/Gradle build outputs.

### Linux (`teknik/` & `packaging/`)
- Capped Loudness-Matched Auto Headroom at **`-4.0 dB`** across **Linux (`UserEQ.py`), C++ (`config.cpp`), and Android (`SystemEqEngine.kt`)** so midrange/vocal loudness stays full and punchy while linked stereo limiters catch transient peaks (stress-tested at `0 dBFS` with all enhancements at 100%: `Classic peak = 0.95`, `Music peak = 0.9199`, `0` NaN/Inf).
- Replaced the hardcoded `Razer Hammerhead V3 USB DAC (1532:058c)` header label in `QtApplication.py` with dynamic detection (`_refresh_headset_label()`) showing the real connected device name and USB VID:PID.
- Updated `Device.py` to prefer any USB stereo ALSA output over built-in PCI speakers when no Razer USB DAC (`1532:057d / 057c / 058c`) is connected.
- Added safe physical-to-virtual sink volume transfer in `Listen.py` on start (setting the physical sink to 100% and Ozix to the user's previous volume) and restoration on exit, eliminating double-volume attenuation.
- Switched Auto Headroom across **Linux (`UserEQ.py`), C++ (`config.cpp`), and Android (`SystemEqEngine.kt`)** from worst-case sine peak (`-23.5 dB`) to loudness-matched mean EQ compensation (`-(mean 50 Hz–12 kHz) - 1.5 dB` = `-14.4 dB` on Music + Enhancements), matching bypass loudness and preventing sudden volume spikes when exiting or bypassing.
- Auto-started the Linux audio engine when opening the Qt GUI (if the headless systemd service is inactive) and fixed `Listen.py` teardown to restore the original system default sink **before** stopping the virtual PipeWire filter.
- Rebuilt `dist/ozix-spatial-audio_1.0.0_amd64.deb` and `dist/ozix-spatial-audio-1.0.0-1.fc44.x86_64.rpm`.
- Fixed RPM packaging to preserve `chmod 1777` on `/opt/ozix-spatial-audio/teknik/sessions` and disabled RPM debuginfo/stripping (`__os_install_post`) so `libozix_limiter.so` and `libozix_music_limiter.so` pass `MANIFEST.json` SHA-256 integrity checks.
- Added timeout fallback message in `Application.apply()` when the background service fails to confirm settings.
- Fixed EQ preset dropdown matching in `QtApplication._refresh_presets()` by comparing quantized slider steps (`0.5 dB`) and displaying `Custom` placeholder instead of falling back to `Default (Flat)`.
- Updated `Device.py` for dynamic stereo ALSA fallback (USB/default/PCI) when no Razer USB DAC (`1532:057d / 057c / 058c`) is connected.

## 0.1.0-dev

Initial source export with the FIR renderer, ten-band EQ, linked stereo limiter, tray integration, and per-account installer.
