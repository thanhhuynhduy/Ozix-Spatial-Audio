# Response model

The runtime uses a single 48 kHz, eight-input, two-ear FIR profile: `thx_hammerhead`. Its channel order, filenames, and SHA-256 checksums are in [`channel-contract-thx-hammerhead.json`](../teknik/model/channel-contract-thx-hammerhead.json). The eight stereo WAV files are in [`teknik/model/ir_thx_hammerhead/`](../teknik/model/ir_thx_hammerhead/). The RL/RR input files are named `BL.wav`/`BR.wav`; follow the contract's channel indices.

The profile was estimated from digital loopback of THX Spatial Audio 2.0.1.21 with a wired Razer Hammerhead V3 USB DAC (`1532:058c`). It represents one measured rendering state, not an acoustic measurement at the ear or a general HRTF collection. Other stereo outputs can use the same software profile, but their acoustic response is not thereby calibrated.

Stereo sources feed only FL and FR. The spatial switch selects the FIR path or dry FL/FR bypass; it does not create surround channels from stereo. A source must deliver additional channels to exercise the corresponding center, LFE, side, and rear filters.

The C limiter plugins are built from source by `build.py`; no proprietary binaries are required at runtime. Build manifests check local file consistency, not distribution authenticity. The original capture reports and measurement notes are in [`reference/`](../reference/).

## Validation limits

Digital loopback comparisons establish behavior only for their recorded settings, signal levels, and device route. They do not establish acoustic equivalence, performance across every game or music source, or safe listening levels. Keep the linked limiter active when using the measured profile, especially with boosted EQ and LFE.
