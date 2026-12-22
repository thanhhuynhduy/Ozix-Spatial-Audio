# Enabled-surround repeatability investigation

## Finding

The original 1.86–2.48% repeat difference is **not explained by a common fractional sample delay or scalar gain**. There is no observed timing drift consistent with a simple sample-rate mismatch. New measurements show a stable, run-dependent response: repeated input is much more reproducible inside a continuous render/capture session than across recreated sessions, even without toggling surround.

The subsequent isolation experiment associates the large difference with **render-stream recreation**, rather than loopback reopening alone. It does **not** identify a particular internal DSP implementation. No proprietary code was inspected and no FIR was fitted.

## Existing-data analysis

`investigate_repeatability.py` uses zero-padded Fourier interpolation to optimize a single joint stereo fractional delay after integer cross-correlation alignment. Unity-gain error and a separately estimated scalar gain are reported independently. Active 100 ms windows check whether the delay changes through the recording. The source and capture sample rates remain nominally 48 kHz.

| Comparison | Integer alignment error | Fractional alignment error | Extra delay, samples |
|---|---:|---:|---:|
| on2 vs on1 | 2.484573% | 2.484544% | -0.0001061 |
| on3 vs on1 | 1.859901% | 1.859901% | +0.0000029 |
| on3 vs on2 | 2.345931% | 2.345907% | +0.0000953 |
| off2 vs off1 | 0.000102% | 0.000102% | approximately zero |
| off3 vs off1 | 0.000126% | 0.000126% | approximately zero |

Separate-ear fitting for on2 vs on1 also fails to explain the residual: estimated delays were -0.0001883 and -0.0000238 samples, with errors still approximately 2.495% and 2.474%. This guards against opposing per-ear delays being hidden in the joint estimate.

Original enabled-pair gain estimates are 0.99960–0.99970 relative to their references. Correcting those gains does not materially reduce error. Residuals persist throughout both isolated-channel noise bursts, rather than being restricted to startup or the first burst. Local delay trends are approximately -0.00040 to +0.00130 apparent ppm. These are diagnostic fit slopes, **not calibrated clock-rate measurements**; short windows, interpolation, DSP changes and finite boundaries can bias them.

## Continuous-session state experiment

Surround was visually verified enabled. Two new independently opened sessions (`state_on_a`, `state_on_b`) each played the exact five-second source six times without closing render or loopback streams between repetitions. Playback remained at the source's -30 dBFS peak ceiling. No microphone was opened. The scripts changed no output volume, default endpoint, enhancement or surround setting during this experiment.

Both physical and virtual loopbacks were captured simultaneously. Physical endpoint and virtual endpoint volume/mute/format snapshots were identical before/after each session and across both sessions. Per-application session volume was not independently logged; the near-unity gain fit is supporting evidence rather than proof of every mixer condition. All new captures had zero clipped samples and no reported PortAudio callback status flags; virtual capture remained digital zero.

Analysis excludes 0.1 seconds at either end of each five-second period. Comparisons inside each session use period 1 as reference:

| Comparison | Aligned waveform error |
|---|---:|
| Session A, periods 2–6 vs period 1 | 0.05146–0.05702% |
| Session B, periods 2–6 vs period 1 | 0.01316–0.02787% |
| Session B vs A, period 2 | 1.890449% |
| Session B vs A, period 6 | 1.890450% |

Between-session fractional correction changes the error by less than 0.000001 percentage points. The estimated extra delay is about 0.00000795 samples and gain about 0.999762 in both period 2 and period 6 comparisons. A 25-second separation between the inspected periods does not reveal accumulating mismatch. That is inconsistent with a simple steady sample-rate offset as the dominant source of the ~1.89% difference. Nominal endpoint formats and this test cannot exclude internal resampling at matching rates, session-specific converter initialization, or other fixed phase-response changes.

The between-session difference persists in late periods. Waiting through several probe repetitions therefore does not make separate sessions converge in this experiment. Continuous modulation is also not supported as the dominant mechanism, since within-session error is tens of times smaller. A smaller state transient or variation remains measurable inside each session.

## Render/capture activation isolation

`isolate_session_state.py` ran two controls without changing the enabled surround setting:

1. Keep render playing the periodic probe continuously; close and reopen only the physical loopback. Record 11 seconds per capture activation.
2. Keep the physical loopback continuously active; close and reopen only the render stream. Restart the same periodic source at phase zero. Record 11 seconds per render activation.

The comparisons use a full source period with 0.1-second margins, located by cross-correlation modulo the five-second source length. Results:

| Only stream recreated | Aligned waveform error | Fractional correction | Gain relative to reference |
|---|---:|---:|---:|
| Physical loopback capture | 0.0285895% | negligible | 0.99999987 |
| Virtual-endpoint render | 1.8601284% | negligible | 0.99994949 |

This isolates a repeatable pattern across the broader investigation: the large response difference is associated with activation of the render path while surround is enabled. Reopening the recorder alone produces a much smaller difference. The isolation portion itself contains one pair per condition; it is exploratory evidence, not an exhaustive driver lifecycle study. Endpoint snapshots remained unchanged and no callback flags or clipping were reported. Exact internal state could reside in the render effect instance, renderer initialization, a render-side converter or another component activated by that stream; assigning it to a named Razer algorithm would exceed the evidence.

All four isolation WAVs have JSON sidecars; exact errors, crop locations, endpoint snapshots and flags are in `session-isolation-analysis.json`.

## Decision before fitting

**Keep cross-session static FIR fitting blocked.** Current evidence supports a session-dependent enabled-path response, with the exact cause unresolved. Do not average separately recreated sessions and label the result a deterministic reference model.

For the next characterization stage, preserve one continuous render/capture session and include repeated control probes interleaved with separate estimation and held-out signals. Record baseline drift and all endpoint/application levels in that same session. A model fitted there would initially be qualified only for that session; it must predict independent held-out content before any porting claim.

The render/capture isolation above has now been performed. A separate surround off/on reset within the same persistent session could distinguish mode-transition state from render-activation state. Driver/app process restart and exact internal converter/DSP initialization remain untested. No reset workaround is claimed to make different render sessions identical.

## Reproduction and artifacts

```powershell
python -B reference/scripts/investigate_repeatability.py
# Verify surround enabled and stop other playback before acquiring new audio.
python -B reference/scripts/route_probe.py --label state_on_c --repeats 6
```

The existing two-train analysis can be reproduced with:

```powershell
python -B reference/scripts/analyze_state_train.py state_on_a
python -B reference/scripts/analyze_state_train.py state_on_b
python -B reference/scripts/compare_state_streams.py
python -B reference/scripts/validate_timing_analysis.py
```

Use a new label for every acquisition. The recorder now refuses to overwrite an existing capture and logs before/after endpoint snapshots. `repeatability-analysis.json`, `state_on_a-analysis.json`, `state_on_b-analysis.json` and `state-stream-comparison.json` contain numeric results. Source/capture hashes are included in the JSON results; `captures/index.json` indexes all recordings.

To reproduce the live isolation, first retain or move the existing isolation dataset because the script deliberately refuses to replace it, verify the same enabled state and silent environment, then run `python -B reference/scripts/isolate_session_state.py`. It plays low-level probes for approximately 47 seconds. Do not listen with headphones during the automated sequence.

Verification: a tapered synthetic multitone check recovered +0.25 samples as +0.24999999 samples and a known 2 ppm rate drift as 2.00000168 ppm. This validates the diagnostic's sensitivity under the synthetic conditions, not the real hardware clocks. Results are in `timing-analysis-validation.json`. Every stored capture hash and sidecar was checked. All investigation scripts passed Python syntax parsing. This is route/timing/state analysis, not a perceptual equivalence or acoustic calibration test.
