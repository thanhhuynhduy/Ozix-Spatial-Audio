# Frozen FIR across independent THX sessions

The FIR from `thx_fir03` remains an approximation on independently reopened render/capture streams, but its error increases above the original held-out result. Stability inside a session does not imply identical processing across sessions. No coefficients were refitted for this experiment, and no Ozix runtime code was changed.

## Protocol

Every acquisition runs in a new Python process and opens new render and physical loopback streams. The existing 48 kHz stereo, -60 dBFS, 480-frame-aligned protocol is unchanged: initial active-renderer qualification, complete corpus warm-up, measured training-shaped content and independent noise/sweep segments, and three repeated gate groups. Training-shaped content remains in the playback schedule to preserve history, but **none of the new data fits any model**.

`validate_frozen_fir.py` loads the original model and verifies its SHA-256 (`7f77d68184740c8ff5926a88eccb7e914de7c2460d46adc5e5ddb2bb894d0131`). Each recorder's integer start alignment is estimated solely from its initial qualification probe, retaining the original artificial 1,024-frame model prefix. There is no validation-specific alignment, fractional delay, gain correction or coefficient optimization. The baseline fir03 noise/sweep results were reproduced exactly by this evaluator.

Validation reuses the original held-out corpus in new sessions. It is independent of coefficient training, but is not newly randomized content, and the warm-up includes those same waveforms. Errors are waveform L2 norms relative to measured output, not perceptual scores.

## Reopening semantics

- `thx_fir04`: independent stream/process, with the existing THX application left running.
- `thx_fir05`: after clicking THX's Close button, verifying that no targetable window remained, and relaunching the installed THX app. All AppEngine, helper and service PIDs/creation times remained unchanged. This was a UI hide/reopen, not a process restart.
- `thx_fir06`: after terminating only the verified `rzappengine.exe` processes under `C:/Program Files/Razer/RzAppEngine`, confirming that all had exited, and relaunching THX. New AppEngine process identities and a new window confirmed a real application-process restart. The main PID changed from 10460 to 11048. THX Helper PID 16608 and THX Service PID 16012 retained their original creation times.

Master on, Hammerhead output and Python assigned THX Spatial Audio were visually verified; Default flat EQ and Bass Boost, Sound Normalization and Vocal Clarity off were also verified, including after the full AppEngine restart. No master toggles or setting edits occurred during acquisition. Calibration controls were not independently re-inspected in this experiment. No microphone, physical volume/default-endpoint change, service restart, driver reset or USB reconnect was used.

## Interpretation and limits

The fixed FIR is useful as a session-derived approximation, but the original 0.45% noise prediction error is not a repeatable cross-session guarantee. Common fractional-delay diagnostics on the pre-gate do not resolve the observed cross-session waveform mismatch; these diagnostics do not alter the reported predictions.

Reopening the interface and restarting AppEngine are distinct interventions. Neither establishes a reset of the audio service or driver's DSP state. Differences were already present before either intervention, so changes after reopening cannot be attributed uniquely to it. Callback/block phase relative to an independently running renderer, persistent DSP state and other route behavior remain hypotheses.

Further work should isolate render creation phase with matched same-stream interventions, then separately test a controlled audio-engine reset. Do not deploy this FIR as a universal THX-equivalent preset or infer an internal stereo-expansion architecture from these two-ear measurements.

## Evidence and rerun

`thx-frozen-fir-validation.json` contains all gate decisions, source/capture hashes, fixed-model predictions and diagnostic comparisons against fir03. `thx-reopen-events.json` references process snapshots and observed UI state. Raw captures/probes and the original model remain local and ignored by Git; capture sidecars/index and `thx-cross-session-source-hashes.json` identify the retained evidence and scripts.

```powershell
# Existing recordings: offline only, with no refitting or playback.
python reference/scripts/validate_frozen_fir.py thx_fir03 thx_fir04 thx_fir05 thx_fir06
# Fresh acquisition, headphones removed and other playback stopped:
python reference/scripts/fir_session.py thx_fir_next
python reference/scripts/validate_frozen_fir.py thx_fir03 thx_fir_next
```
