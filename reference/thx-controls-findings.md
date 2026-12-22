# Stereo structure and master-transition investigation

## Result before FIR fitting

The captures establish **a state-dependent two-input/two-ear transform**, rather than an identity path or an instantaneous stereo mixer. They do not uniquely establish an internal stereo-to-7.1 upmixer. Calibration changes trigger broader route/DSP reconfiguration, which confounds the attempted rear-speaker sensitivity test.

The large master-on transient was reproduced at a much smaller amplitude with a source 30 dB lower. A digital-silence toggle did not reproduce the large event. This favors a signal/state-dependent transition artifact, but does not identify a proprietary algorithm or the exact numeric fault. **Cross-session/transition FIR fitting remains blocked.**

## Why the stereo architecture is not yet identifiable

For a stationary linear configuration, any internal chain from two input channels through N virtual speakers and then two ears has an effective 2×2 transfer operator: `y = R U x = H x`. A filtered crossfeed implementation with the same H has the same observable stereo input/output. Two-ear waveform measurements alone cannot uniquely choose between those internal factorizations. This is a limitation of the observation, not evidence that THX uses either particular architecture. Time-varying/nonlinear behavior requires separate characterization.

The previous held-out instantaneous-matrix control had approximately 87.13% error. That rejects a simple sample-by-sample mixing explanation for that recording; it does not reject filtered crossfeed or prove N-speaker expansion.

## Rear-speaker intervention

All new non-silent sources were reduced to **-60 dBFS peak**. The bottom-right calibration field was changed separately while a persistent stereo stream ran. Screenshot inspection identifies this as the rear-right control. The initial attempted -12 value was clamped by THX to **-6 on blur**. The original value 0 was restored; other gains and distance 53 were preserved.

`thx_stereo_rear_live1`:

- Before the intervention, left-only burst ear RMS was approximately `[0.000417252, 0.000205804]`.
- Later stable periods with the rear-right UI value -6 had RMS approximately `[0.000642611, 0.000310754]`.
- Relative waveform difference versus the first period was approximately 55.30%. The increase at both ears is not a clean demonstration of attenuation of a rear contribution.
- The restore-to-zero observation occurred after this 60-second recording ended. A same-stream restored-baseline comparison is therefore **not available** for the stereo intervention; do not describe it as a completed A/B/A measurement.

`thx_rear_positive1` was then acquired with isolated eight-channel probes in one 56-second stream, using the same rear-right UI control:

- Initial periods again showed ordinary downmix, despite the existing master/app assignment.
- Following the gain intervention, output changed broadly into the spatial-rendering state; the capture also contains a transition peak of 0.01557.
- Initial peak was approximately 0.001; later settled peaks were approximately 0.005529.
- This is **not a valid channel-selective positive control** for -6 dB attenuation: the starting and ending DSP states differ globally. Therefore it cannot establish that rear-speaker energy was generated from the stereo input.

Event timestamps in `thx-control-events.json` are recorded after UI write/blur operations, which may apply earlier; they are not exact effect-commit or sample transition times. Use stable waveform regions and exclude changed periods. All fields were restored to 0 and visually verified afterward.

## Transient controls

Sources and captured output:

| Run | Source peak | Physical capture peak | Important observation |
|---|---:|---:|---|
| thx_stereo_live1, earlier run | 0.0316228 (-30 dBFS) | 0.9850465 | Large event shortly after master-on; predominantly left ear |
| thx_silence_toggle1 | Exactly zero | 0.000005345 | No large event during this silence-toggle sequence |
| thx_low_toggle1 | 0.001 (-60 dBFS) | 0.0301291 | Smaller transition event, again left-ear dominated |

In the original event, **14 consecutive left-ear samples equal the exact positive peak 0.9850465**. Nearby negative excursions also approach -0.985. This is evidence consistent with an internal ceiling/saturation plateau; it does not identify which limiter, clamp or conversion stage produced it. The earlier `clipping_samples == 0` field counts only magnitude ≥1 and **does not prove absence of internal saturation**.

The low-level run's right-ear maximum was approximately 0.003399; later settled stereo peaks were approximately 0.003433. Its left-ear transient reached 0.030129. The ratio of old to new transition maxima is approximately 32.69, close to the 31.62 source-amplitude ratio, but switch phase, internal state and stimulus samples were not matched. This is not an exact linear-scaling measurement. No near-full-scale plateau was observed in the reduced-level control.

Digital silence was sent through an active two-channel stream throughout its control run. The largest output was about -105.4 dBFS. This excludes a fixed near-unit impulse on every toggle in the tested state; it does not exclude history dependence, delayed state clearing, input-driven coefficient changes, resampler/filter state discontinuities or intermittent faults. These remain hypotheses rather than findings.

No new probe above -60 dBFS was played. No physical volume or default endpoint was changed. There was no microphone capture. New recordings reported no callback flags, and endpoint snapshots remained unchanged.

## Decision and next qualification gate

1. Describe the observed stereo behavior as **filtered/binaural cross-ear processing with state-dependent reconfiguration**. Do not claim internal 7.1 expansion from these observations.
2. Require an observed channel-response control at the start of **every** capture session; a prior successful session and green master/app assignment are insufficient.
3. A rear-speaker experiment becomes interpretable only after the same stream has a settled active renderer, the changed control is shown to selectively affect the corresponding real multichannel input, and restoring it reproduces the baseline. The current calibration trial fails that gate.
4. Continue any transient isolation at low source levels or digital silence. To identify its mechanism, use matched input samples and phase while separating coefficient changes, bypass changes and render activation. Existing measurements establish association and level sensitivity, not an exact root cause.
5. Fit no static FIR across bypass transitions, calibration updates or session recreations. A later session-specific model still needs held-out content and a stable effective state.

## Artifacts and rerun

`thx-controls-analysis.json` records source/capture hashes, per-ear peaks, peak plateaus and status metadata. `thx_stereo_rear_live1-analysis.json` and `thx_rear_positive1-analysis.json` contain stable-period diagnostics. `thx-control-events.json` retains UI actions. New raw WAVs, JSON sidecars and probe manifests identify the exact datasets; screenshots document the clamped value and restoration.

```powershell
python -B reference/scripts/analyze_thx_controls.py
python -B reference/scripts/analyze_thx_rear.py thx_stereo_rear_live1
python -B reference/scripts/analyze_thx_rear.py thx_rear_positive1
# Example new low-level acquisition; use a fresh label and record UI events separately.
python -B reference/scripts/route_probe.py --render 'Speakers (THX Spatial)' --label thx_low_next --input-channels 2 --repeats 12 --peak-dbfs -60
```

Final UI: rear gains restored to 0, distance 53, master on, EQ Default and dynamics off as previously verified. No Ozix DSP implementation or FIR fitting was performed.
