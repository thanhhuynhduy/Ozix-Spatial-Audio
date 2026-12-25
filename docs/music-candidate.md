# Experimental Music processor

Music mode is a separate rendering path for comparison with Classic processing. It retains the existing response files and saved EQ gains. EQ bandwidth, first-band frequencies, headroom handling, and peak protection change together.

## Try the candidate

1. Stop the audio engine.
2. Open the **Audio** tab and select **Music candidate (experimental)** under Processing Engine.
3. Choose the intended EQ preset and start at a comfortable level.

To compare, stop the engine and select Classic. The mode control is disabled during playback because the processing graph and latency change. This preference is not saved. A regular application launch starts in Classic. The development command `python3 -B run.py --music-candidate` opens the candidate directly.

The Music path can sound louder, particularly at lower virtual-output settings. Automatic EQ headroom is handled by the candidate protection, so its switch is disabled in this mode. Manual preamp attenuation and output attenuation remain available. The normal Linux engine manages the default output and transfers physical and virtual sink levels during startup and shutdown.

## Scope

The development reference is an archived VLC Rock plus THX Music recording. The same song with a different VLC setting did not produce the same improvement. Results are not evidence of full reference-product equivalence or better perceptual quality across a music library.

The plugin runs without allocation or locks in its processing callback. It preserves state between buffers and supports in-place stereo processing. Total limiter delay is 222 frames at 48 kHz, about 4.63 ms, excluding FIR and audio-stack delay. The interpolated peak estimate and final sample ceiling do not guarantee an intersample true-peak limit.

Production listening, different music, quiet-level transitions, and device-specific behavior still require validation. Saved EQ profiles and the Classic path remain available for comparison.
