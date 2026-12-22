# THX stereo session stability and FIR validation

One session (`thx_fir03`) passed the unchanged 0.5% waveform stability gate and produced a session-specific stereo 2x2 FIR. Held-out simultaneous stereo noise prediction error was **0.4468%**, and stereo sweep error was **1.2505%**. These are relative waveform L2 errors, not perceptual scores or evidence of THX equivalence. No Ozix runtime processing was changed.

## Acquisition and stability

Route: generated float32 stereo at 48 kHz -> Speakers (THX Spatial) -> physical Headphones (Razer Hammerhead V3) WASAPI loopback. Source peak stayed at -60 dBFS. One continuous render/capture session covered qualification, warm-up, training and validation. No master toggle, calibration edit, volume change or stream reopening occurred inside each acquisition. No microphone was opened.

The prior verified UI baseline was master on, Python assigned THX Spatial Audio, Default flat EQ, dynamics off, speaker gains 0 and distance 53; see `thx-controls-findings.md` for software and UI evidence. This experiment did not independently re-inspect every UI control. Endpoint snapshots before/after each run matched, callback flags were empty, and observed cross-ear response confirmed active processing rather than ordinary stereo bypass.

Each gate contains the same isolated left/right noise bursts, repeated three times. Comparisons exclude the first repetition after different preceding content. Acceptance requires repeat error and between-group drift below 0.5%, both cross-ear RMS ratios above 0.03, unchanged endpoint snapshots, no callback flags and capture peak below 0.05.

| Capture | Training period | Full-corpus warm-up | Maximum middle/final drift versus pre gate | Qualified |
|---|---:|---|---:|---|
| thx_fir01 | 65,536 frames | No | 0.7909% | No |
| thx_fir02 | 65,536 frames | Yes | 0.8215% | No |
| thx_fir03 | 61,440 frames | Yes | 0.02429% | Yes |

The first two runs had a 192-frame phase difference between pre and middle gate relative to requested 480-frame render callbacks. Middle and final gates had identical callback phase and differed by only 0.02350% and 0.02880%, respectively. A common fractional delay correction did not resolve the approximately 0.8% discrepancy: estimated changes were only a few millionths of a sample.

In fir03 all segment boundaries and training periods were multiples of 480. Gate drift fell to 0.01976% (middle) and 0.02429% (final); within-group repeat errors were 0.02011-0.02268%. Cross-ear RMS ratios were approximately 0.4692 and 0.4732. Capture peak was 0.00457088, without a large switching transient.

This supports a dependency on stimulus timing relative to render processing. It does **not** identify a 480-frame internal THX block or establish the cause: training content/length and session were also changed. Warm-up alone did not solve the earlier discrepancy. A same-stream matched phase-shift intervention remains necessary to isolate causality. These THX observations do not retroactively explain the older 7.1 Surround Sound captures' 1.86-2.48% inter-session difference.

## Model and independent validation

`models/thx_fir03_2x2.npz` contains four 16,384-tap paths at 48 kHz, array order **tap, output ear [L,R], input [L,R]**. `thx_fir03_input0.wav` and `thx_fir03_input1.wav` each contain the two ear responses for one input. Models and raw WAVs remain local and ignored by Git.

Training used one input at a time with random-phase periodic broadband excitation (seed 73191), six repetitions per input. Only the last four periods estimated coefficients. The model includes an intentional 1,024-frame (21.333 ms) causal prefix; this is **not measured device latency**. Recorder alignment was -101 frames under that convention. DC and Nyquist were unexcited and filled by explicitly documented smooth extrapolation, so those exact frequencies have no accuracy claim. Discarded periodic-impulse energy was about 0.00382% for each input; this is not a bound on total prediction error.

Noise validation uses a different seed (990182), with both inputs active simultaneously. The separate sweep spans 20 Hz-20 kHz, with different left/right trajectories. Neither validation segment was used to estimate coefficients, choose delay/gain, or tune model length. Full-corpus warm-up did include the same validation waveforms, but none of the warm-up output was used for fitting. Thus validation is held out from model estimation, not novel content to the DSP.

| Held-out input | Joint relative error | Left ear | Right ear | Maximum absolute sample error |
|---|---:|---:|---:|---:|
| Stereo noise | 0.4468% | 0.4464% | 0.4471% | 0.00001979 |
| Stereo sweep | 1.2505% | 1.1551% | 1.3760% | 0.00008319 |

Validation errors exceed repeatability noise. The fixed FIR is an approximation; time-dependent/block-dependent processing, model truncation, frequency-boundary estimation and other route effects remain possible contributors. Do not label it bit-exact, infer internal stereo expansion rather than filtered binaural crossfeed, or ship it as a universal THX preset.

Only **one** session has passed the aligned protocol. Three successful independent repetitions, state-reset behavior, different levels, longer recordings and Linux live-route validation remain outstanding. Reopening the renderer must trigger qualification again. This is a measured research artifact, not a completed Windows study or Ozix feature port.

## Reproduction and evidence

`thx_fir01-fir-report.json`, `thx_fir02-fir-report.json`, `thx_fir03-fir-report.json` retain gate decisions; failed runs produced no model. `thx-fir-stability-analysis.json` records callback phases and fractional-delay diagnostics. Capture sidecars retain exact source/capture hashes, endpoint snapshots, segment offsets and acquisition status. Source hashes are in `thx-fir-source-hashes.json`; capture index includes all three recordings.

```powershell
python reference/scripts/fit_session_fir.py --self-test
# With headphones removed and other playback stopped, use a new label:
python reference/scripts/fir_session.py thx_fir_next
python reference/scripts/fit_session_fir.py thx_fir_next
python reference/scripts/analyze_fir_stability.py thx_fir01 thx_fir02 thx_fir03
```

The synthetic known-FIR test passed (noise/sweep errors below 0.00005%) and the gate correctly rejected an injected 2% gain change. This verifies the estimator and rejection path under that synthetic test; it does not establish that THX is a linear time-invariant system.
