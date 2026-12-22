# THX Spatial Audio 2.0.1.21 — Cross-session root cause, 8-channel (7.1) FIR & Ozix comparison

## 1. Cross-session mismatch root cause (`thx_fir03..06`)

Offline analysis ([thx-cross-session-fir-diff.json](thx-cross-session-fir-diff.json), script [analyze_cross_session_firs.py](scripts/analyze_cross_session_firs.py)) fitted session-specific 2×2 FIRs for all four qualified stereo runs. Every session achieved virtually identical own-session held-out accuracy:

| Session | Noise held-out | Sweep held-out |
|---|---:|---:|
| `thx_fir03` | 0.4468% | 1.2505% |
| `thx_fir04` | 0.4459% | 1.2501% |
| `thx_fir05` | 0.4460% | 1.2500% |
| `thx_fir06` | 0.4459% | 1.2499% |

Where the `1.12–1.43%` inter-session difference actually lives:

- **Direct path (`0–2.67 ms`, taps `1024..1152`)**: **0.00% difference** across all sessions (`L->L @1024 = +1.0542`, `R->R @1024 = +1.0542`, `L->R @1036 = +0.6198`, `R->L @1036 = +0.6197`).
- **Magnitude spectrum (`20 Hz–22 kHz`)**: identical within **±0.003 dB** across all bands; mean phase difference is ~`0.00°`.
- **Late reflections / reverb tail (`2.67–64 ms`, taps `1152..4096`)**: energy norm is ~`0.0170` (**−37.5 dB below direct path**), yet accounts for **~99% of the inter-session difference energy**.
- **Short-term persistence**: `thx_fir05` and `thx_fir06` (taken minutes apart, same `RZTHXService` PID 16012) match to **0.0019%** overall (and `0.0000%` above 1 kHz).

This indicates the direct HRTF/ITD/ILD and spectral magnitude are deterministic across sessions, while a low-level (−37.5 dB) tail state varies slowly across sessions.

---

## 2. 8-channel (7.1 → 2.0) acquisition & warmup requirement

Using [fir_session_8ch.py](scripts/fir_session_8ch.py) and [fit_session_fir_8ch.py](scripts/fit_session_fir_8ch.py) (48 kHz, float32, mask `0x63f`: `FL, FR, FC, LFE, RL, RR, SL, SR`, −60 dBFS, 480-frame aligned):

### `thx_8ch_fir01` (no warmup) — **Rejected by gate**
- Initial qualification passed (`repeat ~0.02%`, `cross_ear ~0.454`, `lfe_to_fl = 1.008`, no callback flags).
- However, `pre_gate` vs `middle_gate` jumped by **83.89%** (`FC` dropped from `0.00379` to `0.00204`), and `train_2 (FC)` stepped `0.00121 → 0.00213 → 0.00123` on a constant `0.00022` source.
- `middle_gate` vs `final_gate` then stabilized to `0.109%`.

### `thx_8ch_fir02` (with full 122.2 s warmup) — **Qualified**
- Gate checks:
  - `pre_gate`: `repeat_error = 0.0209%`, `cross_ear = [0.4838, 0.4833]`, `lfe_to_fl = 1.2648`
  - `middle_gate`: `repeat_error = 0.0203%`, `error_vs_pre_gate = 0.0198%`
  - `final_gate`: `repeat_error = 0.0205%`, `error_vs_pre_gate = 0.0191%`
  - `middle_gate` vs `final_gate`: **0.00638%**
- All 8 training channels stabilized to `0.000%–0.048%`.
- Note: `full_capture_peak = 0.5493` occurred at `117.49 s` **during the warmup pass** (before measured start `149.34 s`); the entire measured pass peak was **0.00335** (`-49.5 dBFS`), with zero callback flags and unchanged endpoint snapshots.
- Fitted model: `models/thx_8ch_fir02_8x2.npz` (SHA-256 `4dbf8061554c2e4328be3e3cb62ff67e9a0a4102ce54efcda9b9a6b22c2b6492`, 16,384 taps × 2 ears × 8 inputs, 1,024-frame causal prefix).
- **Held-out simultaneous 8-channel validation** (independent of training, report in [thx_8ch_fir02-fir-report.json](thx_8ch_fir02-fir-report.json)):
  - `heldout_noise_8ch`: **1.1789%** (L: `1.1757%`, R: `1.1822%`) — comparable to Ozix's published BlackShark V3 X 7.1 reference error of `1.085%`.
  - `heldout_sweep_8ch`: **4.7003%** (L: `4.9433%`, R: `4.4916%`).

---

## 3. Comparison: THX Hammerhead V3 (`thx_8ch_fir02`) vs Ozix BlackShark V3 X IRs

From [thx_8ch_fir02-vs-ozix-comparison.json](thx_8ch_fir02-vs-ozix-comparison.json) (script [compare_with_ozix_ir.py](scripts/compare_with_ozix_ir.py)):

| CH | Ozix L/R RMS | THX L/R RMS | Ozix ILD (dB) | THX ILD (dB) | Ozix ITD (fr) | THX ITD (fr) | Level diff (100–8k) | Shape RMS diff |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FL | 0.0122 / 0.0058 | 0.0087 / 0.0042 | +6.48 | +6.30 | +12 | +13 | −3.75 dB | **0.50 dB** |
| FR | 0.0058 / 0.0122 | 0.0042 / 0.0087 | −6.48 | −6.30 | −12 | −13 | −3.75 dB | **0.50 dB** |
| FC | 0.0143 / 0.0143 | 0.0109 / 0.0109 | 0.00 | 0.00 | 0 | 0 | −3.74 dB | **0.50 dB** |
| **LFE** | **0.0009 / 0.0009** | **0.0110 / 0.0110** | 0.00 | 0.00 | 0 | 0 | **+21.97 dB** | **11.58 dB** |
| RL | 0.0110 / 0.0031 | 0.0081 / 0.0022 | +11.04 | +11.31 | +28 | +28 | −3.64 dB | **0.50 dB** |
| RR | 0.0031 / 0.0110 | 0.0022 / 0.0081 | −11.04 | −11.29 | −28 | −28 | −3.64 dB | **0.50 dB** |
| **SL** | 0.0090 / 0.0040 | 0.0088 / 0.0023 | **+7.16** | **+11.71** | **+13** | **+23** | −2.50 dB | **2.42 dB** |
| **SR** | 0.0040 / 0.0090 | 0.0023 / 0.0088 | **−7.16** | **−11.71** | **−13** | **−23** | −2.50 dB | **2.42 dB** |

**Key takeaways:**
1. **FL, FR, FC, RL, RR** share the same core response shape (**0.50 dB** RMS diff from 100 Hz to 8 kHz), a constant `−3.74 dB` level offset, matching ITD (±0–1 frame), and exact L/R symmetry.
2. **SL / SR** represent a meaningfully wider virtual side-speaker geometry in THX 2.0.1.21 (`ITD ±23` vs `±13` frames; `ILD ±11.71` vs `±7.16` dB; shape diff `2.42 dB`).
3. **LFE** is **+21.97 dB** louder in THX 2.0.1.21 (`0.0110` vs `0.0009` in Ozix).
4. **Stereo (`thx_fir03`) vs 8ch `FL/FR` (`thx_8ch_fir02`)**: norm ratio `0.7004` (`−3.09 dB`), same polarity, spectral shape diff **`0.506 dB`** (100–8 kHz), `scaled_diff = 20.54% / 21.78%` at shift `0`.

These are digital loopback measurements, not acoustic ear-coupler calibrations or claims of THX equivalence.

---

## 4. Prioritized Ozix port plan & remaining manual UI tests

### Ready to port / evaluate on Linux
1. **Optional 8ch THX 2.0.1.21 IR profile (separate from Classic BlackShark)**: keep `teknik/model/ir/*.wav` untouched as Classic; add an opt-in selectable IR profile only after verifying LFE headroom (`+21.97 dB` vs BlackShark!) and running Linux live-route checks.
2. **Optional stereo spatial mode**: explicit opt-in mode applying the verified binaural cross-ear transform (off by default; does not silently alter ordinary stereo).
3. **Keep `setup_analog.py` / `install_service.py` independent** from any profile change until tests pass.

### Still requires manual UI toggle / physical test
- **EQ bands & presets** (31 Hz–16 kHz individual cuts/boosts, `Music` vs `Default`).
- **Bass Boost, Sound Normalization, Vocal Clarity** (off/on at multiple intensities).
- **Virtual speaker calibration** (distance/position/gain on a *pre-warmed* active 8ch stream).
- **Game profiles** and **Microphone DSP** (separate opt-in path; never opened in these runs).
