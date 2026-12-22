# THX Spatial Audio 2.0.1.21 — route and processing investigation

Latest: [stereo structure and transient controls](thx-controls-findings.md). Internal upmix remains unidentifiable from the current confounded calibration trial; low-level and silence controls narrow the transient hypotheses. Fitting remains blocked.

Follow-up: [actual stereo live-toggle investigation](thx-stereo-findings.md) confirms cross-ear processing on a real two-channel stream. The master-off UI did not bypass the active transform, and re-enabling changed the response with a large transition transient. The earlier straight-through stereo capture below is session-specific.

## Main result

The currently running software is **THX Spatial Audio 2.0.1.21**, with Razer THX Spatial driver **21.13.12.850**, rather than the previously measured 7.1 Surround Sound product. The default render endpoint is `Speakers (THX Spatial)`: 8 channels, nominal 48 kHz. The selected physical output is `Razer Hammerhead V3 (Headphones)` on USB device `1532:058C`, through the previously user-confirmed USB-A to USB-C adapter.

**Physical Hammerhead WASAPI loopback now captures demonstrable THX spatial processing.** Critically, initial captures still contained an ordinary downmix despite the UI master switch being on and Python being assigned THX Spatial Audio. Switching the master off and back on **during a continuously running eight-channel probe** produced cross-ear output and enabled LFE rendering. This is an observed activation issue in this session, not a proven universal workaround or an identified internal bug.

Earlier findings about the old 7.1 product remain separate. Do not treat its measurements as THX captures or automatically transfer its repeatability conclusions to this new product.

## Observed controls and baseline

Screenshots under `screenshots/thx-*.jpg` document the interface. GPU capture initially failed with `0x887A0005`; reinitializing the Computer Use JavaScript session restored screenshots. Accessibility text was used in the interim.

| Control | Observed state / evidence |
|---|---|
| Master THX switch | Initially on; switched off/on in persistent-stream test; left on |
| Per-application mode | Python initially Stereo; changed explicitly to THX Spatial Audio and verified in mixer |
| Global EQ | Default initially; Music temporarily tested; restored Default |
| EQ band labels | 31, 63, 125, 250, 500 Hz; 1, 2, 4, 8, 16 kHz |
| Bass Boost / Sound Normalization / Vocal Clarity | All three switches visually off; inactive knobs display 55; these features were not measured |
| Calibration | Speaker positions, seven gain fields displaying 0 and distance slider available; distance initially 53 |
| Distance test | UI moved 53 → 0 → 53 before spatial activation was proven; capture did not change. This is **not valid evidence that distance has no effect** |
| Game profiles | Mode described in UI; no game-specific profile tested |
| License | UI displays 15; exact trial/license meaning and expiry not verified; no activation secrets read |
| Microphone | Present but never opened or measured |

Calibration positions and gains were not reset. Default EQ, distance 53 and master on were restored. Python remains assigned THX Spatial Audio for reference testing. Other application assignments and system volume were not changed.

## Route qualification with EQ

All normal probes peak at at most -30 dBFS. Separate isolated L/R deterministic noise bursts were repeated three times in each capture. Initial source files use eight input channels with only FL/FR excited; this is distinct from the later genuinely two-channel test.

The following captures were taken before confirmed spatial activation:

| Capture | Condition | Physical peak |
|---|---|---:|
| thx_default1 | Python Stereo, EQ Default | 0.03162277 |
| thx_spatial_default1 | Python THX, EQ Default | 0.03162277 |
| thx_spatial_music1 | Python THX, EQ Music | 0.08572280 |
| thx_spatial_default2 | Python THX, EQ Default restored | 0.03162277 |

After integer alignment, both Default spatial-label captures match the Stereo baseline exactly in the stored samples; their difference from the source is about **0.0000223%**. Music changes the captured waveform; restoring Default returns to baseline. This first established a point after EQ, **not yet after spatial rendering**. Different recorder startup offsets are not DSP latency measurements.

The initial isolated eight-channel probe also showed an ordinary downmix: FL/FR to their own ears, FC approximately -3.01 dB to each ear, rear/side approximately -6.02 dB to the corresponding ear, and no LFE. No FIR was estimated from those misleading initial spatial-label captures.

## Live activation evidence

`thx_live_toggle` plays eight identical seven-second channel sequences in one persistent stream. `thx-live-events.json` records UTC UI action times; `thx-activation-analysis.json` contains waveform measurements. Event times are not sample-accurate transition markers.

| Period | Master condition | Peak | FL left RMS | FL right RMS |
|---|---|---:|---:|---:|
| 1 | Initial UI-on state, before reset | 0.031622 | 0.0182233 | 0 |
| 3–6 | Master off | 0.031622 | 0.0182233 | 0 |
| 7 | Master restored on | 0.110276 | 0.0289188 | 0.0136507 |
| 8 | Master remains on | 0.110278 | 0.0289188 | 0.0136507 |

Period 2 spans the off transition and should not be treated as a static configuration. Period 7 starts shortly after the on action; it contains a settled FL burst but the session lifecycle still merits further study. Period 8 vs 7 relative waveform error is about **0.0170%**. The observed cross-ear response after re-enabling master is materially different from the ordinary downmix before it.

## New-session confirmation and true stereo test

`thx_verified_channels1` opens a new render/capture session after the successful toggle. Eight isolated channel bursts are repeated three times. Each burst is 0.5 seconds of deterministic noise, separated by 0.25 seconds of silence; seven seconds per period, with leading/trailing silence.

Spatial behavior persists in this new eight-channel session:

- FL and FR feed both ears, with stronger ipsilateral output.
- Center and LFE feed both ears.
- Rear and side inputs feed both ears with channel-dependent levels.
- Period 2 vs 1 error is **0.00938%**; period 3 vs 1 is **0.00511%**.

Exact fixed-slot ear RMS measurements are in `thx-analysis.json`. They are broadband burst levels, not isolated filter gains, full response estimates or acoustic calibration. The peak is 0.116113; there are no clipped samples or reported callback flags.

`thx_verified_stereo1` then explicitly requests **two input channels** from WASAPI, using a two-channel float32 WAV with mask `0x3`, while retaining the THX endpoint and Python's THX assignment. In that tested configuration the output is effectively the source: approximately **0.0000223%** aligned error and zero difference between repeated periods. This is evidence of no observable stereo transform in that particular capture. A later live master-toggle experiment **does** observe cross-ear processing on a two-channel stream; see the follow-up above. These captures demonstrate state dependence rather than universal stereo bypass.

## Data quality and limits

- Physical endpoint loopback responds to both EQ changes and the spatial master activation. Virtual THX endpoint loopback is digital zero in every recorded run; it is not a usable pre-DSP capture point here.
- All captures retain source/capture hashes, endpoint identities, formats, counts and clipping/status metadata. Endpoint volume/mute/format snapshots are unchanged within each run. Application volume, Windows enhancements and communications ducking still need a full controlled baseline record.
- The source WAV mask is explicit. Actual driver-boundary mapping has not been independently instrumented; isolated-channel observations support but do not fully prove the boundary contract.
- No coefficients, proprietary presets or implementation were copied. No FIR, limiter, dynamics or game-profile model was fitted. No Ozix DSP behavior was changed.
- This is one Windows installation and one DAC, with short synthetic probes. It does not establish perceptual equivalence, true-peak protection, complete device calibration or an end-to-end latency.

## Reproduce and next work

```powershell
python -B reference/scripts/route_probe.py --render 'Speakers (THX Spatial)' --label thx_next_channels --corpus channels --repeats 3
python -B reference/scripts/route_probe.py --render 'Speakers (THX Spatial)' --label thx_next_stereo --input-channels 2 --repeats 3
python -B reference/scripts/analyze_thx.py
python -B reference/scripts/analyze_thx_activation.py
```

Stop other playback and remove headphones before automated probes. Verify master state **and the active player assignment**; a THX endpoint name or green switch alone proved insufficient. Use fresh capture labels.

Next priorities: reproduce the activation sequence and two-channel behavior in persistent sessions, then vary calibration with an already verified active spatial path. Only after that should the full impulse/sweep/held-out corpus, dynamics controls and a session-qualified FIR estimate proceed. Raw WAVs and screenshots stay local and are ignored by Git. `thx-system.json`, `thx-environment.json`, `thx-analysis.json`, `thx-activation-analysis.json`, source manifests, capture sidecars/index and scripts provide the handoff.
