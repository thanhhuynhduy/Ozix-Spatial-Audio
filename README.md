<p align="center"><img src="teknik/icons/128.png" width="96" alt="Ozix Spatial Audio Razer-green headset icon"></p>

# Ozix Spatial Audio

Spatial headphone audio, measured THX 2.0.1.21 enhancements, and a 10-band equalizer for Linux, built on PipeWire.

Ozix exposes a virtual 7.1 output (`blackshark.spatial.app`) and renders it to stereo headphones using a measured **THX Hammerhead V3 8-channel FIR** response model, live PipeWire EQ and enhancement filters, per-channel calibration, linked stereo peak limiting, and a clean English-only Qt settings interface.

> **Credits:** Originally created by **[Phalcon132](https://github.com/Phalcon132/Ozix-Spatial-Audio)**. This fork focuses on English-only UX, a Razer-green visual identity, the measured wired Razer Hammerhead V3 (`1532:058c`) 8-channel IR profile, live enhancement/bypass controls, and PipeWire verification improvements.

## Features

- **8-channel FIR spatial renderer** at 48 kHz using sixteen 16,384-tap paths from the measured **THX Hammerhead V3 8ch** loopback model (`teknik/model/ir_thx_hammerhead/`).
- **Live Spatial ON/OFF bypass** directly inside the PipeWire graph (`preMixL/R`), switching seamlessly between 7.1 virtual surround and clean stereo dry signal.
- **Measured THX 2.0.1.21 enhancement curves** composed into the live EQ graph:
  - **Bass Boost** (low-band lift across 31–125 Hz)
  - **Sound Normalization** (mild loudness contour & makeup gain)
  - **Vocal Clarity** (2 kHz presence boost with flanking dips)
- **10-band peaking EQ** with built-in **Music (THX Measured)** preset, custom saved presets (up to 30), manual preamp attenuation, output attenuation, and automatic EQ headroom (clamped cleanly to PipeWire's `[-20, +20] dB` `bq_peaking` limit).
- **7.1 per-channel calibration** (`FL`, `FR`, `FC`, `LFE`, `RL`, `RR`, `SL`, `SR`), optional **Center Reference Boost (+4 dB)**, and **Distance** surround trim (`0..100`).
- **Two processing engines**:
  - **Classic (7.1 FIR)** — 10-band `Q=1.4` EQ with linked stereo look-ahead limiter (~1.65 ms delay, 0.95 ceiling).
  - **Music candidate (experimental)** — two-octave EQ (`37/64 Hz` low bands) with streaming peak guard (222-frame delay, ±0.92 clamp).
- **Optional headless systemd user service** toggled straight from the GUI or via `install_service.py`.

## Interface Tabs

- **AUDIO** — Spatial ON/OFF bypass, Processing Engine selector, IR Response Profile info, THX enhancements (Bass Boost / Sound Normalization / Vocal Clarity), Preamp / Output Attenuation / Auto EQ Headroom, and Background Service toggle.
- **EQ** — 10-band vertical EQ sliders, EQ enable switch, preset selector (`Default (Flat)`, `Music (THX Measured)`, and custom presets), Save As, Flat, and Delete.
- **CALIBRATION** — Per-channel 7.1 gain sliders (`-12` to `+12 dB`), Center Reference Boost (+4 dB on `FC`), Virtual Speaker Distance Trim (`53` neutral, `0` = `+2 dB` surround, `100` = `-3 dB` surround), and Reset.

## Requirements

- x86-64 Linux with glibc, PipeWire, and PulseAudio compatibility (`pipewire-pulse`).
- Python 3.11+, `PySide6` (`QtWidgets`), and a C compiler (`cc`).
- Required CLI tools on `PATH`:

```text
pipewire  pactl  pacat  pw-dump  pw-cli  pw-metadata
```

Optional tools: `parec` (for diagnostics/loopback checks) and `amixer` (for hardware PCM logging).

## Build and Run

```sh
# 1. Build the C LADSPA limiters and generate runtime manifests
python3 -B build.py

# 2. Verify package files
python3 -B run.py --check-files

# 3. Install PySide6 if not installed globally
python3 -m venv .venv
.venv/bin/pip install PySide6-Essentials

# 4. Launch the Qt GUI
.venv/bin/python -B run.py
```

Click **Start Engine**, then select **Ozix Spatial Audio** in your desktop sound settings (or route specific apps to it). Start at a comfortable listening level—note that the measured THX Hammerhead V3 `LFE` response is louder than older reference models.

### Headless & Analog Setup

- **Headless user service (USB headset):**
  ```sh
  python3 -B install_service.py
  ```
  Installs to `~/.local/share/ozix-spatial-audio` and enables `ozix-spatial-audio.service`.
- **3.5 mm PCI analog headset:**
  ```sh
  python3 -B setup_analog.py
  python3 -B setup_analog.py --sink <SINK_NAME>
  ```
- **Desktop launcher / tray install:**
  ```sh
  python3 -B install.py
  ```

## Supported Devices

Auto-detection accepts Razer USB stereo outputs (`1532:057d`, `1532:057c`, `1532:058c`). Analog PCI stereo outputs can be explicitly selected via `OZIX_ANALOG_SINK=<SINK_NAME>` or `setup_analog.py`.

## Verification

```sh
# Unit tests
python3 -B -m unittest tests/test_runtime.py tests/test_music.py -v

# Language check (English only)
python3 -B -m unittest tests/test_interface.py -k LanguageChecks -v

# Isolated PipeWire graph control schema check
OZIX_TEST_PIPEWIRE=1 python3 -B -m unittest tests/test_pipewire.py -v
```

## Documentation

- [Audio architecture](docs/architecture.md)
- [Response model notes](docs/model.md)
- [Experimental Music processor](docs/music-candidate.md)
- [Diagnostics](docs/diagnostics.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Windows Razer reference port spec](docs/windows-razer-reference-port-spec.md)

## Disclaimer & Credits

- **Original repository & author:** [Phalcon132/Ozix-Spatial-Audio](https://github.com/Phalcon132/Ozix-Spatial-Audio) — core PipeWire filter-chain engine, C stereo limiters, runtime architecture, and original project concept.
- Ozix is an independent project with no affiliation with or endorsement from Razer or THX.
- Measured loopback IRs are digital transfer functions from a single reference configuration, not ear-coupler acoustic calibrations or claims of full THX equivalence.
- See [THIRD_PARTY.md](THIRD_PARTY.md) for component origins. A project-wide license has not yet been selected.
