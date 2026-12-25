# Troubleshooting

## No stereo output found

Ozix prefers Razer USB product IDs `1532:057d`, `1532:057c`, and `1532:058c`, then other stereo USB ALSA outputs, then a stereo PCI/default output. Select a stereo profile in desktop sound settings. The included FIR profile is the measured Hammerhead V3 digital loopback model; device detection does not change the FIR profile or calibrate another headset acoustically.

For a 3.5 mm headset on a PCI analog output, the system cannot identify the headset model. To explicitly route Ozix to that output, launch it with `OZIX_ANALOG_SINK=alsa_output.pci-0000_00_1f.3.analog-stereo python3 -B run.py` (replace the sink name with yours from `pactl list short sinks`). Verify the analog port really feeds the headset before starting. Disable any other virtual surround processor to avoid applying spatial processing twice.

## Engine running, no sound

Check the application's output route, both physical and virtual mute controls, and the headset's hardware PCM level. On some setups, PCM may return at a low value after startup or reconnection. Ozix records the observed PCM state when `amixer` is available. It does not alter it.

If both direct headset output and Ozix remain silent, check the headset's own power and connection state. A running graph only confirms the software path exists.

## Crackling or low volume

If playback crackles, compare the same app routed directly to the physical sink and through Ozix. Watch Ozix's output row in `pw-top`: a rising `ERR` count indicates missed PipeWire processing deadlines. A larger graph quantum can reduce deadline misses at the cost of added latency. Also check the effective EQ curve: many positive bands combined with Bass Boost, Normalization and Vocal Clarity can drive the linked limiter hard. Temporarily use flat EQ with enhancements off to distinguish processing overload from gain-related distortion; then restore settings with adequate preamp attenuation. Adjust the physical DAC volume and the Ozix virtual sink volume separately when comparing loudness. Do not raise the virtual sink above 100% to compensate for excessive negative preamp.

Verify the selected profile, the source application's own EQ and volume, and both output levels. Another effects application on the same route can apply additional processing. The optional center adjustment affects multichannel sources with an active center input.

## Limiter cannot load

Run `python3 -B build.py` with an x86-64 Linux C compiler. The current native build expects glibc. A checkout without the built plugin is not ready to install.

## Tray unavailable

The settings window stays visible if the tray helper cannot connect to a tray host. PySide6 QtWidgets is required for the helper. Complete exit is available from the settings window.
