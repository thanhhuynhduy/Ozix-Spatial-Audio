# Troubleshooting

## No supported headset

The main application recognizes BlackShark V3 X USB product IDs 057d and 057c and Hammerhead V3 USB DAC product ID 058c from vendor 1532. Choose a stereo profile in the desktop sound settings. The FIR response remains calibrated to the BlackShark reference. Bluetooth and other headset families need separate device support.

For a 3.5 mm headset on a PCI analog output, the system cannot identify the headset model. To explicitly route Ozix to that output, launch it with `OZIX_ANALOG_SINK=alsa_output.pci-0000_00_1f.3.analog-stereo python3 -B run.py` (replace the sink name with yours from `pactl list short sinks`). Verify the analog port really feeds the headset before starting. This uses the existing BlackShark calibrated spatial response, not a headset-specific calibration. Disable any other virtual surround processor to avoid applying spatial processing twice.

## Engine running, no sound

Check the application's output route, both physical and virtual mute controls, and the headset's hardware PCM level. On some setups, PCM may return at a low value after startup or reconnection. Ozix records the observed PCM state when `amixer` is available. It does not alter it.

If both direct headset output and Ozix remain silent, check the headset's own power and connection state. A running graph only confirms the software path exists.

## EQ or volume differs between applications

Verify the selected profile, the source application's own EQ and volume, and both output levels. Another effects application on the same route can apply additional processing. The optional center adjustment affects multichannel sources with an active center input.

## Limiter cannot load

Run `python3 -B build.py` with an x86-64 Linux C compiler. The current native build expects glibc. A checkout without the built plugin is not ready to install.

## Tray unavailable

The settings window stays visible if the tray helper cannot connect to a tray host. PySide6 QtWidgets is required for the helper. Complete exit is available from the settings window.
