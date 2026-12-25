# Windows reference study and independent Ozix feature port

## Handoff brief for the Windows Codex agent

Work from a Windows 10/11 machine on which the **wired Razer Hammerhead V3** and its supplied USB-C DAC are recognized by Razer's software. The DAC may connect through a data-capable USB-A male to USB-C female adapter. First establish exactly which Razer product, version, license, device profile and audio route are active. Measure its observable input/output behavior. Then implement independently reproducible features in Ozix, with tests and a comparison report. Do not label an approximation as THX-equivalent.

This document is a specification, not a claim that every Razer feature is available for this device or that Windows loopback always exposes the post-THX signal. Record unsupported features and failed capture methods explicitly.

## 1. Existing project and target

The upstream Ozix project is a Linux PipeWire filter chain. Its main path is eight input channels at 48 kHz to two output channels through sixteen 16,384-tap FIR paths, then a ten-band EQ, gain, linked limiter and sample clamp. The FIR data came from a **single BlackShark V3 X reference configuration**. It is not a general HRTF library or a Hammerhead calibration. The current source checkout has local additions for Hammerhead V3 USB ID `1532:058c` and a headless service; these local additions are separate from the upstream author's original work. The active Linux service uses the default Classic settings and is not controlled by the Qt GUI.

Read these files before designing probes or changing code:

- `README.md`, `docs/model.md`, `docs/architecture.md`, `docs/diagnostics.md`
- `teknik/model/channel-contract-thx-hammerhead.json`, `teknik/CalibrationGraph.py`, `teknik/Graph.py`
- `teknik/UserEQ.py`, `teknik/MusicEQ.py`, `teknik/OutputGuard.py`
- `teknik/Device.py`, `teknik/Listen.py`, `teknik/Application.py`, `teknik/QtApplication.py`
- `tests/test_runtime.py`, `tests/test_pipewire.py`, `tests/test_music.py`

Ozix input order is **FL, FR, FC, LFE, RL, RR, SL, SR**. The files for RL and RR are named `BL.wav` and `BR.wav`; preserve the channel contract rather than guessing from filenames. Stereo playback usually occupies FL and FR. Ozix currently has no deliberate stereo-to-surround expansion.

## 2. Goals and boundaries

### Goals

1. Determine which Razer features actually work with the wired Hammerhead V3 and its USB DAC on the reference Windows machine.
2. Capture matched, repeatable digital input/output pairs for Classic/THX spatial rendering and each available user control.
3. Characterize whether Razer's **stereo-source spatial mode** differs from ordinary stereo rendering, and which settings change that difference.
4. Specify and implement independent Ozix equivalents for confirmed, useful features: stereo spatial mode, virtual speaker controls, normalization, bass/voice processing, game profiles and microphone controls, in that order only after evidence supports each one.
5. Preserve Ozix's existing multichannel behavior unless a measured improvement and regression checks justify a change.

### Boundaries

- Do not copy, redistribute, decompile or ship Razer binaries, firmware, keys, private files or proprietary presets. Use externally observable behavior and independently written code. Record the Razer software version so results are reproducible.
- Do not assume a GUI label maps to one DSP algorithm. Change one control at a time and observe the output.
- Do not assume a USB audio descriptor, digital loopback or EQ plot measures the acoustic response at the ear. Headphone-specific acoustic tuning requires a suitable ear-coupler measurement or a trustworthy measured response for the exact device and fit.
- Keep microphone measurements and playback measurements separate. A mic input being present is not proof that mic DSP is active.
- Never call a result “bit exact,” “THX equivalent,” or “Hammerhead calibrated” without corresponding evidence. Report uncertainty and conditions.

## 3. Reference environment record

Create `reference/environment.json` with at least:

| Field | Required value |
|---|---|
| `windows_build`, `architecture` | Full OS build and CPU architecture |
| `razer_app_name`, `razer_app_version` | Synapse 4, standalone THX app, or other exact product and version |
| `license_or_trial_state` | Feature availability state; never include activation secrets |
| `headset_model`, `usb_vid_pid`, `dac_firmware` | Read from Windows device information where available |
| `usb_connection` | Direct USB-C or USB-A adapter brand/model and hub chain |
| `render_endpoint`, `capture_endpoint` | Exact Windows endpoint names and IDs, with IDs sanitized if needed |
| `endpoint_format` | Shared-mode sample rate, bit depth, channel count and channel mask |
| `razer_mode`, `eq`, `virtual_speakers`, `mic_controls` | Every enabled setting at baseline |
| `system_volume`, `app_volume`, `razer_volume` | Exact values; avoid comparing unmatched levels |
| `driver_and_capture_tools` | Names and versions of all tools used |

Capture screenshots of every relevant Razer page and Windows sound setting into `reference/screenshots/`, but redact accounts, email addresses, license codes and device serials. Note whether a feature is absent, greyed out, licensed separately or exposed only for a different Razer product. Do not infer Hammerhead availability from a generic THX marketing page.

## 4. Prove the signal path before measuring DSP

Map the path from test player to Razer virtual endpoint, Razer processing, physical Hammerhead DAC and headphones. Record the endpoint format at **each observable stage**. Determine whether WASAPI loopback on the Razer virtual endpoint returns pre-DSP audio, post-DSP audio or silence. Determine whether loopback on the physical DAC returns post-DSP audio. Verify with a control that causes an unmistakable measurable change (for example, a large safe EQ cut), then restore baseline.

Use a capture method only after this route test passes. A valid baseline requires:

- Known test samples leave the player at the intended channel count and channel mask.
- The Razer application reports the intended mode and physical output target.
- The captured signal changes when a known Razer DSP setting changes, yet returns to baseline when restored.
- No other app is playing, recording, normalizing, spatializing or applying EQ on that route.
- Windows enhancements, loudness equalization, communication ducking and third-party effects are recorded and disabled unless they are the subject of the test.

If clean post-DSP digital loopback is impossible, record that limitation. An analog loopback from the DAC to a separate calibrated capture interface may establish the full output path, but it introduces DAC/ADC response and level effects. Measure a bypass/control path through the same hardware and never present analog captures as exact digital DSP output. Do not connect an amplified headphone output to a mic input without appropriate attenuation and protection.

## 5. Deterministic probe corpus

Generate probes locally from code, without copyrighted media. Keep the generator script and its seed. Store the canonical sources as 48 kHz, 32-bit float WAV with documented channel mask; store SHA-256 hashes. Avoid any peak above -6 dBFS for the normal linear probe set. Include 0.5 s leading and trailing digital silence per file. Use a unique ID in the filename and manifest.

Required probes:

| ID | Input | Purpose |
|---|---|---|
| `silence` | Stereo and 7.1 digital zero, 5 s | Noise, mute and auto-gain state |
| `impulse_{channel}` | One low-level impulse in each of FL, FR, FC, LFE, RL, RR, SL, SR | Channel order, latency, FIR response and crossfeed |
| `sweep_{channel}` | One logarithmic sweep per channel, approximately 20 Hz–20 kHz at -24 dBFS | Frequency and phase response |
| `noise_{channel}` | Deterministic band-limited noise per channel at -30 dBFS | Linear-response estimate and channel leakage |
| `stereo_center` | Identical L/R speech-shaped or noise signal | Stereo spatial behavior and center image |
| `stereo_pan` | Left-only, right-only and moving pan | Stereo expansion and stability |
| `stereo_scene` | Synthetic dry sources panned at known positions | Distinguish spatialization from EQ/crossfeed |
| `level_steps` | Matched bursts at -36, -24, -12 and -6 dBFS | Compression, normalization and limiter behavior |
| `transients` | Separated short pulses and dense bursts | Attack, release, pumping and clipping |
| `multitone` | Several incommensurate frequencies at safe level | Nonlinearity and intermodulation indicators |

Generate a 5.1 variant as well as 7.1 where the player and Razer endpoint accept it. Record exact Windows channel masks, because a player reporting “7.1” does not prove the app received the desired channel order. The core linear study should use each channel in isolation before simultaneous-channel probes.

For nonlinear tests, start low, increase only after confirming the capture path, and avoid headphone listening during automated sweeps. Never infer a perceived loudness advantage from unmatched digital peak values.

## 6. Measurement matrix

Run each row below from a clean Razer baseline. Save the complete setting state for every capture. Change only the stated control. Repeat baseline after each group to detect drift or hidden automatic state.

| Group | Configurations to compare | Main question |
|---|---|---|
| Routing | Spatial off/on; stereo, 5.1 and 7.1 inputs | Does Razer change channel routing or downmix before capture? |
| Stereo spatial | Off/on for `stereo_center`, `stereo_pan`, `stereo_scene` | Is there a genuine stereo-source spatial transform, and is it time invariant? |
| Virtual speaker calibration | Each available position, distance and level control changed separately | Which transfer paths change, by how much, and are channels independent? |
| EQ | Flat, one band at a time at safe positive/negative values, presets | Filter centers, width, gain, ordering and headroom |
| Game profiles | Available game/profile, Competitive/Immersive if present | Are they EQ-only, spatial changes or dynamics changes? |
| Normalization | Off/on over level steps and silence-separated bursts | Threshold, gain range, adaptation and release |
| Bass and voice | Each control off/on at several intensities | Frequency dependence, channel dependence and interaction |
| Limiter | Increasing safe levels with isolated and simultaneous channels | Ceiling, linked gain and attack/release |
| Mic | Raw Windows capture versus each available mic control | Input gain, gating, denoise, compression and latency |

Do not brute-force the full cross-product. First isolate each control. Test interactions only after individual behaviors are characterized, especially spatial + EQ, spatial + normalization and profile + manual EQ. A feature unavailable on the wired Hammerhead is documented as unavailable, not silently borrowed from another Razer device.

## 7. Capture procedure and quality gates

For each configuration:

1. Apply settings, wait for the UI and endpoint to settle, and save a screenshot or machine-readable setting record.
2. Play the exact hashed source. Record pre-DSP input if accessible and post-DSP output simultaneously when possible. Record both L/R output channels as lossless WAV or raw PCM with an accompanying format descriptor.
3. Repeat at least three times for static settings. Confirm the app has not changed its mode, endpoint, volume or license state between repetitions.
4. Check clipping, dropped frames, unexpected channel conversion, sample-rate conversion, silence, automatic volume changes and capture-device relocation.
5. Align input/output by cross-correlation. Report latency in frames and seconds. For time-varying processing, report a range rather than a single forced alignment.
6. Compare repeated captures after alignment. A deterministic linear response should be stable within capture noise. If it is not, investigate dynamic DSP or the capture route before fitting coefficients.

For an FIR estimate, calculate both ear responses for each input channel and compare prediction against **held-out** noise, sweep and simultaneous-channel probes. Do not fit and validate on the same signal. Characterize sample rate and state reset on app restart. For level-dependent processing, report transfer curves and transient envelopes rather than one impulse response.

Every capture must have a `*.json` sidecar with source hash, input/output format, channel mask, Razer settings, tool versions, endpoint IDs, capture route, UTC timestamp, sample count, clipping count and any warning. Add an index file listing all captures and SHA-256 hashes. Store raw source and capture files outside Git by default; summaries and independently written code may be committed.

## 8. Analysis outputs

Produce a concise `reference/findings.md` with:

- A verified route diagram and whether each capture point is pre- or post-DSP.
- A feature availability table for this exact headset and Razer software version.
- Per-channel impulse/frequency-response plots, interaural level/time differences and channel leakage.
- Stereo spatial on/off evidence using matched input and level. State whether it is mere EQ/crossfeed, a virtual-speaker transform, dynamic processing or still unresolved.
- EQ gain and bandwidth estimates; normalization and limiter curves; measured latency.
- At least one held-out prediction test with numeric error and a clear statement of what the error does **not** measure.
- A separate microphone findings section. Do not combine playback and mic metrics.
- A priority list of Ozix changes, each with expected benefit, evidence, technical risk and remaining unknowns.

Plots should show axes, units, channel labels, sample rate and capture ID. Preserve the raw measurements needed to reproduce conclusions, but share only data the owner has authorized and reviewed. Do not include personal audio, accounts, device serials, license data or proprietary binaries in the repo.

## 9. Porting rules for Ozix

Implement one feature per reviewable change. Each feature must have an independent design and a test against synthetic input. Keep the existing Classic 7.1 path available as a comparison. Use an explicit mode for stereo spatialization rather than silently changing all stereo material. Preserve the documented input order and 48 kHz contract unless a migration is designed and tested. Ensure channel maps remain correct at the PipeWire boundary.

For every implemented feature, deliver:

- User-facing setting and persistence behavior, with a safe default and an obvious off switch.
- DSP implementation that is bounded for silence, NaN/Inf, extreme finite values and rapid setting changes.
- Peak/headroom behavior and measured added latency; do not confuse a sample ceiling with true-peak protection.
- Tests for channel routing, level, state transitions and regression of the existing 7.1 renderer.
- A comparison against the corresponding Windows reference captures, including held-out signals and limits of the comparison.
- A Linux live-route check through Ozix to a physical stereo sink. A successful digital route does not prove perceptual quality.

Microphone processing must be a separate opt-in path with its own input/output routing and privacy indication. It must not silently record or retain microphone audio. Any game-specific profile must name the game/version and explain whether it changes EQ, spatial rendering, dynamics or several of them.

## 10. Definition of done and handoff package

The Windows phase is complete when the agent can show: (1) exact Razer feature availability for wired Hammerhead V3, (2) a verified post-processing capture point or a documented reason it is unavailable, (3) reproducible matched captures for the available priority features, and (4) a findings report that separates observed behavior from inference. If clean captures cannot be obtained, stop coefficient fitting and hand off the route investigation instead.

An Ozix port is complete only when its feature has a reproducible test, a safe off state, documented latency/headroom, a held-out comparison where a valid reference exists, and a Linux listening/route validation plan. No fixed numeric error target is imposed before the reference capture quality is known. Do not claim perceptual equivalence from waveform metrics alone.

Suggested handoff layout:

```text
reference/
  environment.json
  findings.md
  probes/generate.py
  probes/manifest.json
  captures/index.json
  captures/<capture-id>.wav
  captures/<capture-id>.json
  plots/
  screenshots/
  scripts/
```

In the final Windows-agent report, list exactly what was measured, what was implemented, what remains unverified, how to rerun the probes, and which files should be transferred to the Linux agent. Give the source revision and hashes of both probe and capture datasets. Do not mark the project done merely because the Razer UI opens or because a virtual audio device appears.

## References

- Ozix source: `README.md`, `docs/model.md`, `docs/architecture.md`, `teknik/model/channel-contract-thx-hammerhead.json`.
- [Razer Hammerhead V3 Wired product page](https://www.razer.com/mobile-earphones/razer-hammerhead-v3-wired-earbuds): advertised USB-C DAC, mic controls and PC customization.
- [Razer THX Spatial Audio product page](https://www.razer.com/thx-spatial-audio): advertised stereo-source surround, virtual speaker calibration, EQ and other controls. Availability varies by app, license and device.
- [Razer Synapse 4 page](https://www.razer.com/synapse-4): current platform and software information.
