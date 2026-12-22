# Windows route investigation — 2026-12-22

Follow-up: [repeatability investigation](repeatability-findings.md) rejects common fractional delay as the dominant explanation. Stream isolation finds ~1.8601% difference when only render is recreated, versus ~0.0286% when only loopback capture is recreated. Cross-session fitting remains blocked.

Latest THX follow-up: [session stability and FIR validation](thx-fir-findings.md). A continuous stereo session with 480-frame-aligned probe boundaries passed stability checks; a session-specific 2x2 FIR achieved 0.4468% noise and 1.2505% sweep held-out error. Cross-session reproducibility and the broader port remain unverified. The original 7.1 Surround Sound results below are historical and concern a different installed product.

## Result

Physical Hammerhead WASAPI loopback captures a change caused by the Razer **7.1 Surround Sound** toggle. This is an observed post-effect capture point for that control and tested route. It is not a verified THX Spatial Audio capture, and it does not establish that every downstream effect or DAC processing stage is captured.

The virtual 7.1 endpoint loopback returned digital zero in all six runs. It is unusable as an input reference in this configuration. Do not describe it as a verified pre-DSP capture point.

Static response fitting is blocked: enabled captures differ by 1.86–2.48% after integer-sample alignment. Investigate fractional delay, resampling, dynamic state, effect modulation and route timing before estimating coefficients.

## Environment and availability

| Item | Observed result |
|---|---|
| Windows | Windows 11 Pro 25H2, build 26200.7623, AMD64 |
| Hardware | Razer Hammerhead V3, USB VID/PID 1532:058C; present and OK |
| USB connection | USB-A to USB-C female adapter, confirmed by user; model unknown |
| Installed Razer product | 7.1 Surround Sound 1.0.1.21; Razer AppEngine UI |
| Virtual audio driver | Razer 4.10.42.816 |
| Synapse / standalone THX | Not found in inspected app and uninstall inventories; no disk-wide absence claim |
| Activation | Surround toggle works; license type/expiry unknown; UI advertises THX upgrade |
| Selected Razer output | Razer Hammerhead V3 (Headphones) |
| Spatial switch | Available, tested on/off/on and restored to on |
| EQ / speaker calibration / normalization / bass / voice / game profiles | Not exposed on inspected main page; not tested |
| Microphone | Endpoint present; DSP availability unknown; no mic streams opened |

Registry shared endpoint formats: virtual 48 kHz, 8-channel PCM16, mask `0x63f`; DAC 48 kHz, stereo PCM16, mask `0x3`. Test clients request 48 kHz float32. Endpoint volume snapshots after the six runs are in `environment.json`; both scalars were approximately 0.20069. No volume setting was changed by these scripts. Historical per-run app/session volume was not recorded, so this is not a fully controlled baseline for the later DSP study.

## Observed route

```mermaid
flowchart LR
    P[Deterministic float32 probe player] --> V[7.1 Surround Sound render endpoint]
    V --> R[Razer surround enabled or bypassed]
    R --> H[Hammerhead stereo render endpoint]
    H --> D[USB DAC and headphones]
    V -.-> Z[Virtual WASAPI loopback: all zero]
    H -.-> C[Physical WASAPI loopback: responds to surround toggle]
```

Input files have an explicit Windows mask `0x63f` and order FL, FR, FC, LFE, BL, BR, SL, SR. BL/BR correspond to Ozix RL/RR. Only FL and FR are excited in this preliminary route gate. The mask actually delivered by PortAudio at the driver boundary has not been independently verified. This is not yet a multichannel routing validation.

## Procedure and measurements

User confirmed headphones were removed and other audio stopped before playback. The probe has deterministic independent left-only and right-only uniform-noise segments, seed 1532058, peak at most -30 dBFS, 48 kHz float32, five seconds total, with at least 0.5 seconds leading/trailing silence. This preliminary broadband route probe is not the complete band-limited corpus in the specification.

Each run explicitly renders into the virtual endpoint while simultaneously recording the physical and virtual WASAPI loopbacks. Microphone devices are excluded by the script. Order: `on1`, `off1`, `on2`, `on3`, `off2`, `off3`, then restore on. These are three enabled and three bypass captures, including one initial on/off/on restoration check. Screenshot evidence is saved locally under `screenshots/`.

| Measurement | Result |
|---|---|
| Virtual loopback peak, all runs | Exactly zero |
| Physical loopback peak, bypass | 0.03162277 |
| Physical loopback peak, enabled | 0.04435593–0.04461891 |
| Bypass versus source, aligned relative waveform error | Approximately 0.00376%, all three runs |
| Enabled versus source, aligned relative waveform difference | Approximately 85.28%, all three runs |
| Enabled repeat versus on1 | on2: 2.4846%; on3: 1.8599% |
| Clipped samples / reported callback flags | Zero / none, all six runs |

Differences use `norm(capture - reference) / norm(reference)` after integer cross-correlation alignment, without gain fitting. They are not perceptual quality scores. Enabled/bypass comparisons use different denominators when the reference changes. Peak changes alone do not identify a spatial transform or establish perceived loudness.

Capture alignment includes recorder startup offset; the ~0.34–0.36 second offsets in the JSON are **not DSP latency**. No end-to-end or added DSP latency is claimed. Callback flags do not independently prove absence of every dropped frame. WAV files are float32 containers after endpoint conversion, not proof of 32-bit effective precision.

`route-analysis.json` contains exact numeric results and hashes. Every capture has a JSON sidecar; `captures/index.json` indexes WAV hashes. WAVs, screenshots and local dependency binaries are ignored by Git. Scripts and summaries contain no proprietary DSP code or presets.

## Rerun

Use Python 3.15 x64 on Windows. From the repository root:

```powershell
python -m pip install --target reference/tools --only-binary=:all: -r reference/requirements-windows.txt
python -B reference/scripts/inspect_environment.py
python -B reference/scripts/route_probe.py --inventory
# Remove headphones from ears, stop other audio, and visually verify the Razer state.
python -B reference/scripts/route_probe.py --label on1
# Switch surround off in Razer and wait for the UI to settle.
python -B reference/scripts/route_probe.py --label off1
# Restore on, wait, then repeat with distinct labels.
python -B reference/scripts/route_probe.py --label on2
python -B reference/scripts/analyze_route.py
```

The player writes only to the explicitly named virtual endpoint and preserves Windows defaults and volume. Use unique labels; the updated script rejects reused capture labels. Device names and expected channel counts are deliberately exact and must be reviewed if the environment changes.

PyAudioWPatch's documented loopback approach is used: [project documentation](https://pypi.org/project/PyAudioWPatch/0.2.12.9/).

## Remaining work and handoff

1. Resolve enabled-state repeatability before coefficient fitting; compare fractional alignment and time-local residuals using new held-out probes.
2. Record per-run session volumes, enhancements, spatial settings, communications ducking and effect-chain conditions. Current snapshots cannot establish their historical state.
3. Establish exact THX/Synapse product availability and license separately if THX reference measurements are required. The current data characterize the installed 7.1 product only.
4. Verify all input channels and the actual render mask, then generate the full stereo/5.1/7.1 probe corpus and complete the applicable matrix. No FIR, feature equivalence or Ozix DSP port has been implemented.
5. Microphone DSP remains a separate, unmeasured task. Linux live-route validation remains pending.

Transfer `environment.json`, `findings.md`, `scripts/`, `requirements-windows.txt`, `probes/manifest.json`, `route-analysis.json`, `wasapi-inventory.json`, `source-hashes.json`, capture sidecars/index and the locally retained WAV files when authorized. Screenshots are local evidence. The shell could not find Git, so source revision is unavailable; `source-hashes.json` identifies the inspected source snapshot and investigation scripts instead.
