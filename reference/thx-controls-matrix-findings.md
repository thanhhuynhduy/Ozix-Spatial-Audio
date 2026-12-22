# THX Spatial Audio 2.0.1.21 — UI control measurement matrix

All playback probes used [measure_control.py](scripts/measure_control.py) (48 kHz float32, physical `Headphones (Razer Hammerhead V3) [Loopback]`, peak capped at −30 dBFS, zero clipping and zero callback flags, endpoints unchanged). Microphone capture is reported separately and kept out of playback metrics.

## 1. Spectral / EQ controls (delta vs `baseline_eq`)

| Control | 31 Hz | 62 Hz | 125 Hz | 250 Hz | 500 Hz | 1 kHz | 2 kHz | 4 kHz | 8 kHz | 16 kHz | Active RMS Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EQ `Music`** (`eq_music`) | +6.63 | +8.40 | +6.65 | +3.19 | +1.82 | +3.01 | +4.94 | +6.28 | +5.80 | +2.29 | **+5.33 dB** |
| **Bass Boost ON (55)** (`bass_on_eq`) | **+5.03** | **+5.30** | **+3.62** | −0.12 | −0.20 | −0.05 | −0.01 | 0.00 | 0.00 | 0.00 | +0.07 dB |
| **Vocal Clarity ON (55)** (`vocal_on_eq`) | −0.03 | −0.03 | −0.16 | −0.61 | **−2.03** | **+5.33** | **+7.52** | **+5.35** | **−1.88** | −0.40 | **+4.39 dB** |
| **Single EQ band `31 Hz = −6 dB`** (`eq_1k_m6`*) | **−5.24** | **−3.50** | **−1.14** | −0.33 | −0.08 | −0.02 | −0.01 | 0.00 | 0.00 | 0.00 | −0.02 dB |

*\*Note: the label `eq_1k_m6` reflects the requested 1 kHz band, but the measured curve is unmistakably the **31 Hz** band (−5.24 dB @ 31 Hz, −3.50 dB @ 62 Hz, −1.14 dB @ 125 Hz).*

**Summary:**
- **EQ `Music`** is a V-shape curve with **no automatic headroom subtraction** (+8.40 dB max @ 62 Hz, +5.33 dB RMS).
- **Bass Boost (55)** is a **linear low-band filter** (31–125 Hz, ~+5 dB peak; flat above 250 Hz).
- **Vocal Clarity (55)** is a **2 kHz presence peaking filter** (+7.52 dB @ 2 kHz, +5.3 dB @ 1 & 4 kHz) with flanking dips (~−2 dB @ 500 Hz and 8 kHz).
- **Single 31 Hz band** confirms a smooth ~1.5–2 octave transition into 62–125 Hz.

## 2. Dynamics controls (`--mode dynamics`)

| Control | −60 dBFS gain | −48 dBFS gain | −36 dBFS gain | −30 dBFS gain | Notes |
|---|---:|---:|---:|---:|---|
| **`baseline_dyn`** | +4.94 dB | +4.95 dB | +4.85 dB | *(repeated −36: +4.95)* | Linear reference |
| **Bass Boost ON (55)** (`bass_on_dyn`) | +5.02 dB | +5.03 dB | +4.91 dB | *(repeated −36: +5.01)* | Constant `+0.06..+0.08 dB` vs baseline (linear) |
| **Sound Normalization ON (55)** (`norm_on_dyn`) | **+6.81 dB** | **+6.81 dB** | **+6.72 dB** | **+6.79 dB** | Constant **`+1.86 dB`** boost; mild loudness tilt (+4.16 @ 31 Hz, +0.90 @ 4 kHz, +4.07 @ 16 kHz); no compression threshold hit below −30 dBFS |

## 3. Virtual speaker calibration (`--mode 8ch`, delta vs `baseline_8ch`)

| Control | FL (L/R) | FR (L/R) | FC (L/R) | LFE (L/R) | RL (L/R) | RR (L/R) | SL (L/R) | SR (L/R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Distance 53 → 0`** (`calib_dist0_8ch`) | −0.001 / −0.003 | +0.002 / −0.001 | 0.000 / −0.001 | 0.000 / 0.000 | +0.002 / −0.001 | 0.000 / 0.000 | −0.001 / −0.001 | +0.004 / 0.000 |
| **`RR = −6 dB`** (`calib_rr_m6_8ch`) | −3.13 / −2.91 | −2.91 / −3.12 | −2.78 / −2.78 | −2.08 / −2.08 | −2.94 / −2.96 | **−2.92 / −2.92** | −2.79 / −2.93 | −2.91 / −2.79 |

- **`Distance 53 → 0`**: no measurable RMS/ILD/lag change (`lag = +0`); waveform L2 diff (`1.26%`) matches the usual cross-session tail variance (`1.1–1.4%`).
- **`RR = −6 dB`**: **confirms global DSP reconfiguration/scaling**, not selective rear-right attenuation — all 8 channels dropped ~`2.8–3.1 dB` (`LFE: −2.08 dB`) while `RR` ILD stayed `-11.255 dB` vs baseline `-11.257 dB`.

## 4. Microphone (separate raw capture, opt-in)

- Endpoint: `Microphone (Razer Hammerhead V3)`
- Capture: `captures/ctrl_mic_raw.wav` (5 s, 48 kHz, 2 channels float32, no callback flags)
- Peak: `0.05818`, ambient RMS: **`−53.78 dBFS`**
- No THX microphone DSP controls were detected on this standalone THX Spatial Audio UI.

## 5. Remaining / cleanup reminder

- Restore the pulled EQ band (`31 Hz`) back to `0 dB` (`Default`) if you haven't already.
- **Game profiles** were not tested (no active game profile selected in the mixer).
- Next optional step: **port selected findings to Ozix (Linux)** (e.g., opt-in Bass Boost / Vocal Clarity presets or an optional THX Hammerhead 8ch IR profile keeping Classic BlackShark intact).
