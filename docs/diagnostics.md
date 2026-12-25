# Diagnostics

Ozix stores local engine status, routing data, and logs under `teknik/sessions/`. These may contain application names, device identifiers, and local paths. Review them before sharing. The directory is ignored by Git.

The Qt interface has Audio, EQ, and Calibration tabs. Game watch and measurement code remains available for development in `teknik/RollingCapture.py` and `teknik/Measure.py`, but it is not exposed by the current Qt interface. Those tools can capture audio when explicitly run; normal playback does not save audio.

For a live route check, compare the default sink from `pactl get-default-sink` with the Ozix virtual sink `blackshark.spatial.app`, then inspect the physical target in the GUI. To investigate crackle, watch the output node's `ERR` counter in `pw-top` while playing the same source directly and through Ozix. See [troubleshooting](troubleshooting.md).
