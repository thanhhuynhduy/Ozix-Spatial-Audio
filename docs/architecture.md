# Ozix Spatial Audio — Architecture & Cross-Platform Porting Guide

This document is the single source of truth for understanding Ozix's signal path, DSP math, data contracts, and runtime lifecycle so agents and engineers can maintain the Linux engine or port it cleanly to **Android** and **iOS**.

---

## 1. Signal Graph (48 kHz, 8ch → 2ch)

```mermaid
flowchart LR
    A["7.1 Input (FL,FR,FC,LFE,RL,RR,SL,SR)"] --> B["Per-channel mixers (source0..7)"]
    B --> C["16x 16,384-tap FIR Convolvers"]
    C --> D["Stereo sum (mixL / mixR)"]
    D --> E["Live Bypass (preMixL / preMixR)"]
    B -->|"Dry FL/FR bypass"| E
    E --> F["Preamp + Auto Headroom (eqPreL / eqPreR)"]
    F --> G["10x Peaking Biquad EQ per ear (eqL0..9 / eqR0..9)"]
    G --> H["Output Attenuation (outputL / outputR)"]
    H --> I["Linked Stereo Limiter (LADSPA C plugin)"]
    I --> J["Final Sample Clamp (±0.95 / ±0.92)"]
    J --> K["Stereo Output (FL, FR)"]
```

In **Music candidate** mode (`processing="music"`), `outputL/R` attenuation is placed **after** the limiter, EQ bands 0–1 shift from `31/63 Hz` to `37/64 Hz` with two-octave Q values, auto fixed EQ headroom is disabled (handled by the streaming peak guard), and limiter latency is 222 frames (~4.63 ms @ 48 kHz, clamp `±0.92`).

---

## 2. Channel & IR Contract (Platform-Independent)

Defined in [channel-contract-thx-hammerhead.json](file:///home/thanhhd/Ozix-Spatial-Audio/teknik/model/channel-contract-thx-hammerhead.json):

| Index | Position | IR File | Format |
|---:|---|---|---|
| 0 | `FL` | `ir_thx_hammerhead/FL.wav` | 48 kHz, stereo (L/R ear), IEEE float32 (`fmt=3`), 16,384 taps |
| 1 | `FR` | `ir_thx_hammerhead/FR.wav` | same |
| 2 | `FC` | `ir_thx_hammerhead/FC.wav` | same |
| 3 | `LFE` | `ir_thx_hammerhead/LFE.wav` | same |
| 4 | `RL` | `ir_thx_hammerhead/BL.wav` | same (note filename `BL.wav`) |
| 5 | `RR` | `ir_thx_hammerhead/BR.wav` | same (note filename `BR.wav`) |
| 6 | `SL` | `ir_thx_hammerhead/SL.wav` | same |
| 7 | `SR` | `ir_thx_hammerhead/SR.wav` | same |

- **Source:** Measured digital loopback IR from THX Spatial Audio `2.0.1.21` with wired Razer Hammerhead V3 (`1532:058c`).
- **Important headroom note:** `LFE` is significantly louder than earlier reference profiles (`+21.97 dB` vs BlackShark V3 X), and `SL/SR` have wider ITD (`±23` frames vs `±13`). Keep the linked stereo limiter active on every platform.
- **No silent upmixing:** Stereo sources feed `FL`/`FR` (`source0`/`source1`). Bypass (`spatial_enabled=False`) cross-routes `source0:Out -> preMixL:In 2` and `source1:Out -> preMixR:In 2` cleanly (verified `-240 dB` cross-ear leakage).

---

## 3. DSP Parameters & Measured Curves (`schema: 5`)

Implemented in [UserEQ.py](file:///home/thanhhd/Ozix-Spatial-Audio/teknik/UserEQ.py) and [MusicEQ.py](file:///home/thanhhd/Ozix-Spatial-Audio/teknik/MusicEQ.py):

- **EQ frequencies (Classic):** `[31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]` Hz, `Q = 1.4`.
- **EQ frequencies (Music):** `[37, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]` Hz, two-octave bandwidth Q.
- **Composed band clamp:** `[-20.0, +20.0] dB` per band (matches PipeWire `bq_peaking:Gain` hard limit; verified live via `pw-cli`).
- **THX 2.0.1.21 enhancement curves** (reference slider level = `55`, linearly scaled by `level / 55.0`):
  - `BASS_BOOST_CURVE_55 = [5.03, 5.30, 3.62, -0.12, -0.20, -0.05, -0.01, 0.0, 0.0, 0.0]`
  - `NORMALIZATION_CURVE_55 = [4.16, 3.17, 2.41, 2.70, 2.76, 1.66, 1.17, 0.90, 1.74, 4.07]`
  - `VOCAL_CLARITY_CURVE_55 = [-0.03, -0.03, -0.16, -0.61, -2.03, 5.33, 7.52, 5.35, -1.88, -0.40]`
- **Built-in preset `Music (THX Measured)`:** `[6.6, 8.4, 6.7, 3.2, 1.8, 3.0, 4.9, 6.3, 5.8, 2.3]`.
- **Center reference boost:** adds `+4.0 dB` to `source2` (`FC`) when `center_reference=True`.
- **Distance surround trim (`0..100`):** `53` = `0.0 dB`; `<53` interpolates linearly up to `+2.0 dB` at `0`; `>53` interpolates down to `-3.0 dB` at `100`. Applied to `RL, RR, SL, SR` (`source4..7`).
- **Auto headroom:** samples composite frequency response across `[0..24 kHz]` and applies `preamp_db - ceil((peak + 0.05)*10)/10`.
- **Settings file:** `~/.config/blackshark-spatial/settings-v4.json` (`schema: 5`, atomic temp-file writes, max 30 user presets).

---

## 4. C Limiter Implementations (Portable DSP Core)

Both limiters are pure, lock-free, allocation-free C11 callbacks with zero Linux-specific audio deps:
- [ozix_limiter.c](file:///home/thanhhd/Ozix-Spatial-Audio/teknik/source/ozix_limiter.c) — Classic: 80-frame peak window, 79-frame look-ahead (~1.65 ms @ 48 kHz), attack/release smoothing, `0.95` ceiling.
- [ozix_music_limiter.c](file:///home/thanhhd/Ozix-Spatial-Audio/teknik/source/ozix_music_limiter.c) — Music: 4-phase 32-tap interpolation estimate, centered 129-frame max, dual 64-frame moving averages, 222-frame delay (~4.63 ms @ 48 kHz), `±0.92` clamp, NaN/Inf/extreme-input sanitization.

---

## 5. Module Map (`teknik/`)

| Module | Responsibility |
|---|---|
| `CalibrationGraph.py` | IR profile registry (`thx_hammerhead`), channel-contract loader, 16-path convolver builder |
| `Graph.py` | Full PipeWire filter-chain graph assembly (`source0..7`, `preMixL/R`, `eqPre`, `bq_peaking`, `outputL/R`, `OutputGuard`) |
| `UserEQ.py` | Schema v5 validation/migration, THX curve composition, biquad response, auto headroom, atomic JSON persistence |
| `MusicEQ.py` | Experimental two-octave EQ curve and Q formula |
| `OutputGuard.py` | LADSPA limiter plugin loader and final sample clamp nodes |
| `EQControl.py` | PID/serial-verified live PipeWire parameter updates via `pw-dump` / `pw-cli` |
| `Device.py` | Razer USB (`1532:057d`, `057c`, `058c`) & explicit PCI analog sink detection |
| `OutputRouting.py` / `NativeRoutes.py` | Owned-output reconnection across USB mode switches without touching system defaults |
| `Listen.py` | Headless PipeWire engine runner, route watchdog, request/state IPC |
| `QtApplication.py` | English-only 3-tab Qt UI (`AUDIO`, `EQ`, `CALIBRATION`), systemd service toggle |
| `Application.py` | Controller lifecycle (engine subprocess, request IDs, tray integration) |
| `Tray.py` | Separate Qt system tray helper process with multi-size raster icons |
| `Locale.py` | English-only helper keeping legacy translation lookup |
| `LabAudio.py` | Dependency-free float32 WAV parser/writer and SHA-256 manifest verifier |

---

## 6. Porting Guide: Android & iOS

The DSP core is deliberately simple and self-contained: **partitioned FFT convolution + RBJ peaking biquads + linked stereo C limiter**.

### Shared Assets to Reuse Directly
1. `teknik/model/ir_thx_hammerhead/*.wav` + `channel-contract-thx-hammerhead.json` (16 × 16,384 float32 taps @ 48 kHz; `~1 MB` total!).
2. `teknik/source/ozix_limiter.c` and `ozix_music_limiter.c` (strip the LADSPA descriptor wrapper and call the process function directly inside your audio callback).
3. `UserEQ.py` parameter schema (`schema: 5`), RBJ peaking coefficients, THX enhancement curves, auto-headroom calculation, and distance trim curve.

### Android Port Blueprint
- **Audio I/O:** Use **Oboe** (`AAudio` backend, 48 kHz, `PerformanceMode::LowLatency`, `SharingMode::Shared`).
- **System-wide vs App-local:**
  - *System-wide:* implement an `AudioEffect` / `DynamicsProcessing`-style service where allowed, or capture playback via `AudioPlaybackCaptureConfiguration` (API 29+, excludes DRM/restricted apps).
  - *In-app player:* process decoded PCM buffers directly in C++ via JNI/NDK before writing to Oboe.
- **DSP implementation (C++17 NDK):**
  - Partitioned uniform FFT convolution (`pffft` or `kissfft`, block size `256` or `512`) for the 16 FIR paths (8×2). Skip inactive zero channels (e.g., only run `FL`/`FR` when input is stereo — cuts CPU by **75%**!).
  - 10 cascaded RBJ peaking biquads per ear (exact formula in `UserEQ.coefficients`), smoothing gain changes over ~10 ms to avoid zipper noise.
  - Reuse `ozix_limiter.c` / `ozix_music_limiter.c` directly.
- **Persistence & UI:** Store `schema: 5` JSON in `SharedPreferences` / app files dir; render the exact 3 tabs (`AUDIO`, `EQ`, `CALIBRATION`) in Jetpack Compose.

### iOS Port Blueprint
- **Audio I/O:** Use **`AVAudioEngine`** (in-app) or an **Audio Unit v3 (`AUAudioUnit`)** extension (for host apps like AUM/Logic/players supporting AUv3). iOS does **not** allow third-party apps to apply system-wide EQ/virtual surround over arbitrary apps like Apple Music/Spotify without root/private APIs.
- **DSP implementation (C++ / Objective-C++ inside `internalRenderBlock`):**
  - Zero allocations, zero locks on the real-time render thread.
  - Use Apple **Accelerate (`vDSP_conv` / `vDSP_fft_zrip`)** or `AVAudioUnitEQ` + partitioned FFT convolver for the 16 IR paths; `vDSP` makes 16,384-tap stereo convolution trivially fast (<1% CPU on Apple Silicon).
  - Skip inactive channels on stereo input.
  - Reuse `ozix_limiter.c` / `ozix_music_limiter.c` verbatim.
- **Persistence & UI:** Store `schema: 5` JSON via `Codable` in App Group `UserDefaults`/file container; build the 3 tabs in SwiftUI.
- **Headphone routing:** Monitor `AVAudioSession.routeChangeNotification` to detect wired/USB-C DAC (`Razer Hammerhead V3`) vs Bluetooth AirPods and auto-bypass or switch profile cleanly.
