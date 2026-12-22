# Actual two-channel source: live THX master toggle

Follow-up: [stereo structure and transient controls](thx-controls-findings.md) finds the calibration test confounded by global DSP reconfiguration, and a smaller master-on transient with a source 30 dB lower. The original 0.985 event contains a peak plateau, so zero samples above ±1 must not be read as absence of internal saturation.

## Finding

**A real two-channel stream can receive a cross-ear THX transform in this installation. It is not universally bypassed.** The previously captured straight-through stereo result was dependent on the session/activation state and must not be generalized to all stereo playback.

This experiment proves observable stereo processing, not a particular stereo-to-7.1 expansion algorithm. A binaural virtual-speaker transform and filtered crossfeed have not been distinguished. No FIR was fitted or ported.

## Controlled stream

`thx_stereo_live1` explicitly opens the WASAPI render stream with **two channels**, float32, 48 kHz, to `Speakers (THX Spatial)`. Its source WAV has two channels and mask `0x3`; it is not an eight-channel file with six silent channels. Independent L-only and R-only noise bursts repeat twelve times in a single 60-second stream, without reopening render or either loopback. Source peak is at most -30 dBFS.

Python is visibly assigned THX Spatial Audio in the application mixer. The master was initially on, set off at source-relative approximately 13.335 seconds, and restored on at approximately 31.850 seconds. UTC action observations are in `thx-stereo-live-events.json`. State labels in the analysis refer to **the UI switch**, not proof that the effect has actually bypassed.

Default EQ remained selected; the final screenshot verifies flat displayed EQ and Bass Boost, Sound Normalization and Vocal Clarity switches off. Calibration was not changed in this experiment. Physical/virtual endpoint volume, mute and format snapshots are unchanged before/after. Microphone streams were never opened.

## Results

All RMS values below use the interior of a left-only source burst. The source right channel is digital zero in that interval.

| UI state | Stable periods | Left ear RMS | Right ear RMS | Typical physical peak |
|---|---|---:|---:|---:|
| Initially on | 1–2 | 0.0131944 | 0.00650814 | 0.0444915 |
| Off | 4–6 | 0.0131944 | 0.00650814 | 0.0444915 |
| Restored on | 8–12 | 0.0291425 | 0.0137322 | 0.10877 |

The right-only burst similarly produces output at both ears. Cross-ear content is already present in the initial-on state and persists after the toggle. That rules out a straight-through identity/bypass explanation for this capture.

The off UI state does **not** remove the existing transform from the continuously open stream: period 4 vs period 1 difference is approximately 0.0133%. Re-enabling master changes both level and waveform; restored-on vs off error is approximately 124.21%, using the off waveform as denominator. Such waveform error is not a quality or loudness score. It is not a clean static on-versus-bypass comparison because the off label did not produce a verified bypass.

After restoring on, periods 9–12 differ from period 8 by approximately **0.0127–0.0234%**. Left-burst RMS rises by about 2.21x ipsilaterally and 2.11x contralaterally relative to the initial state, so scalar gain alone is not assumed to explain the transition. The simple instantaneous stereo-matrix control in the JSON uses separate train/test sample subsets; even rejecting that model would not establish full multichannel expansion over filtered crossfeed.

## Transition anomaly

At source-relative approximately **31.954 seconds**, shortly after the restore-on UI action, physical loopback peaks at **0.9850465** despite the low-level source. There are 368 samples above magnitude 0.25; subsequent settled periods peak around 0.10877. No samples reach magnitude 1, and no PortAudio callback flags are reported. This transient is retained in the raw WAV and explicitly excluded from stable-period comparisons. No further level-increase probe was performed.

This activation transient and the stale processing in the off UI state require investigation before treating master toggles as safe, deterministic DSP state resets or fitting one model across transitions.

## Interpretation

- **Not simple bypass:** two-channel input demonstrably produces cross-ear output in this session.
- **Not yet proven stereo-to-7.1 expansion:** filtered crossfeed, binaural virtual-speaker processing and routing/upmix inside Windows/THX remain possible explanations. The exact driver-boundary channel mapping has not been independently instrumented.
- **Master UI is insufficient evidence of effective state:** an off switch did not remove the active transform from the open stream, and restoring on changed response and produced a transient.
- **Prior null stereo capture is superseded as a general conclusion:** it remains a valid observation of that earlier session, not proof that THX cannot process stereo sources.

Physical loopback contains the transform. Virtual THX loopback remains digital zero. The evidence does not address acoustic response, perceived spatial quality, every application or every THX license/profile.

## Reproduction and handoff

```powershell
python -B reference/scripts/route_probe.py --render 'Speakers (THX Spatial)' --label thx_stereo_next --input-channels 2 --repeats 12
```

Use a new label; stop other playback and remove headphones for automated probing. Capture the initial UI state, then manually or through the documented UI automation set master off and restore on while the same stream stays alive. Record UTC actions with a fresh event log. Preserve generous stable intervals; do not include the transition transient in stationary comparisons.

To reproduce the existing offline analysis:

```powershell
python -B reference/scripts/analyze_thx_stereo_toggle.py
```

Artifacts: `captures/thx_stereo_live1_{physical,virtual}.wav` and JSON sidecars, `probes/route_lr_seed1532058_repeat12_stereo.wav`, its manifest, `thx-stereo-live-events.json`, `thx-stereo-toggle-analysis.json`, and `screenshots/thx-stereo-*.jpg`. Hashes identify source/capture files; raw WAVs and screenshots remain ignored by Git. The master is left on, Python assigned THX Spatial Audio, EQ Default, and dynamics switches off.
