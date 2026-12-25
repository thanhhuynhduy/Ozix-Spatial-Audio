<p align="center"><img src="teknik/icons/128.png" width="96" alt="Ozix Spatial Audio Razer-green headset icon"></p>

# Ozix Spatial Audio

Cross-platform spatial headphone audio, measured THX 2.0.1.21 enhancements, and a 10-band equalizer for **Linux (PipeWire)** and **Android 10+ (API 29+)**, powered by a shared portable **C++17 DSP core (`native/ozix-dsp/`)**.

> **Credits:** Originally created by **[Phalcon132](https://github.com/Phalcon132/Ozix-Spatial-Audio)**. This fork adds dynamic stereo device detection on Linux, RPM packaging fixes, a standalone C++17 DSP library, and a full Android 10+ app with Poweramp-style `DynamicsProcessing` System EQ, Media3 7.1 playback, `AudioPlaybackCapture`, and a retro Razer-green UI.

---

## Features

### Core DSP (Shared C++17 & Linux PipeWire)
- **8-channel FIR spatial renderer** at 48 kHz using sixteen 16,384-tap paths from the measured **THX Hammerhead V3 8ch** digital loopback model (`teknik/model/ir_thx_hammerhead/`). Stereo input occupies FL/FR; Ozix does not upmix stereo into discrete surround channels.
- **Live Spatial ON/OFF bypass** switching cleanly between 7.1 virtual surround and dry stereo `FL/FR`.
- **Measured THX 2.0.1.21 enhancement curves**: Bass Boost, Sound Normalization, and Vocal Clarity (linearly scaled by `level / 55.0`).
- **10-band peaking EQ** with built-in **Music (THX Measured)** preset, custom presets (up to 30 on Linux), manual preamp, output attenuation, and **Loudness-Matched Auto EQ Headroom** (mean `50 Hz–12 kHz + 1.5 dB`, capped at `-4.0 dB` so midrange stays full & punchy while limiters catch transient peaks).
- **7.1 per-channel calibration** (`FL`, `FR`, `FC`, `LFE`, `RL`, `RR`, `SL`, `SR`), **Center Reference Boost (+4 dB)**, and **Distance** surround trim (`0..100`).
- **Two processing modes**:
  - **Classic (7.1 FIR)** — `Q=1.4`, linked stereo look-ahead limiter (~1.65 ms delay, `0.95` ceiling).
  - **Music Mode** — two-octave EQ (`37/64 Hz` low bands), streaming peak guard (222-frame delay, `±0.92` clamp).

### Linux (PipeWire + Qt)
- Virtual 7.1 sink (`blackshark.spatial.app`) routing **all default desktop audio** through Ozix — automatically starts & sets as default output when opening the GUI (when background service is disabled), and restores the original default sink **before** tearing down the filter on exit.
- **Dynamic stereo device detection** in `teknik/Device.py` (prioritizes Razer USB `1532:057d / 057c / 058c`, automatically falls back to any stereo USB ALSA headset/DAC before built-in speakers/PCI), displays the real connected device name & USB VID:PID in the Qt header, and transfers/restores physical sink volume on start/exit to prevent double-volume attenuation.
- Systemd user service (`ozix-spatial-audio.service`) with clean timeout handling and `.deb` / `.rpm` packaging (`packaging/build_packages.py`).
- Generated Linux packages are written to `dist/`. They are build artifacts and are not stored in Git.

### Android 10+ (API 29+ · Kotlin / Compose / NDK / Oboe)
- **System EQ (All Apps, incl. DRM)** via Android `DynamicsProcessing` — supports `session 0` (when ROM permits), broadcast session tracking, and **Advanced Player Tracking (`DUMP` permission)** verified live on **YouTube** (`AudioFlinger`).
- **In-App Media3 Player** supporting stereo, 5.1, and 7.1 WAV/FLAC/MP3 with an automatic `44.1 → 48 kHz` resampler.
- **`AudioPlaybackCapture` Service** (Android 10+) with `MediaProjection` and DRM silence detection warnings.
- **USB Audio Auto-Launch** (`USB_DEVICE_ATTACHED` for USB Audio Class `1/1`, not hardcoded to any vendor).
- **Dynamic Audio Routing** (`AudioDeviceMonitor`) with automatic speaker bypass on both Oboe and Media3.
- **Battery & Performance**: skip-silent-channels (75% fewer FFT channel blocks on stereo) and ARM64 NEON SIMD complex MAC.
- **Retro Razer-Green UI**: neobrutalist cream paper (`#FFFBF1`) + Razer green (`#44D62C`), hard offset shadows, custom `RetroSwitch` & hardware-fader `RetroSlider`, bundled `American Captain` + `Space Grotesk` + `Space Mono` fonts, and Ozix launcher icons.

---

## Quick Start

### Linux
```sh
python3 -B build.py
python3 -m venv .venv
.venv/bin/pip install PySide6-Essentials
.venv/bin/python -B run.py --check-files
.venv/bin/python -B run.py
```

The GUI requires PySide6 (`PySide6-Essentials`). On launch, Ozix selects an available stereo output and exposes a virtual 7.1 sink. A 3.5 mm headset connected to an analog port cannot identify its model to the PC. See [troubleshooting](docs/troubleshooting.md) for routing and crackle checks.

Build `.deb` and `.rpm` packages:
```sh
python3 -B packaging/build_packages.py
```

Install the resulting package for your distribution. The installed runtime lives under `/opt/ozix-spatial-audio`, so removing the source checkout will not remove the installed app. User settings are stored in `~/.config/blackshark-spatial/settings-v4.json`.

### Core C++17 DSP (`native/ozix-dsp`)
```sh
cmake -S native/ozix-dsp -B native/ozix-dsp/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build native/ozix-dsp/build
ctest --test-dir native/ozix-dsp/build --output-on-failure
```

### Android 10+ (`android/`)
```sh
cd android
gradle assembleDebug --no-daemon
adb install -r app/build/outputs/apk/debug/app-debug.apk

# Optional: enable Advanced Player Tracking (YouTube & non-broadcasting apps)
adb shell pm grant com.ozix.spatial android.permission.DUMP
```
See [android/README.md](android/README.md) for full details and Android 10 compatibility notes.

---

## Documentation
- [Audio architecture & porting guide](docs/architecture.md)
- [Android 10+ app guide](android/README.md)
- [Response model notes](docs/model.md)
- [Experimental Music processor](docs/music-candidate.md)
- [Diagnostics](docs/diagnostics.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Changelog](CHANGELOG.md)
- [Windows Razer reference port spec](docs/windows-razer-reference-port-spec.md)

## Disclaimer & Credits
- **Original repository & author:** [Phalcon132/Ozix-Spatial-Audio](https://github.com/Phalcon132/Ozix-Spatial-Audio)
- Independent project with no affiliation with or endorsement from Razer or THX.
- Note: `android/app/src/main/res/font/american_captain.ttf` is licensed for **personal use** (replace before commercial distribution).
- See [THIRD_PARTY.md](THIRD_PARTY.md) for component origins.
