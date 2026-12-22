#!/usr/bin/env python3
"""Cross-check ozix-dsp C++ math constants & headroom directly against teknik/UserEQ.py."""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'teknik'))
import UserEQ
import MusicEQ


def main():
    s = UserEQ.defaults()
    s['gains_db'] = list(UserEQ.MUSIC_PRESET_GAINS)
    s['bass_boost'] = True
    s['bass_boost_level'] = 55.0
    s['normalization'] = True
    s['normalization_level'] = 55.0
    s['vocal_clarity'] = True
    s['vocal_clarity_level'] = 55.0
    s['center_reference'] = True
    s['distance'] = 53.0

    print('Python effective_gains_db:', [round(v, 4) for v in UserEQ.effective_gains_db(s)])
    print('Python classic headroom:  ', round(UserEQ.compensation(s), 4), 'dB')
    print('Python music eqPre gain:  ', round(MusicEQ.controls(s)['eqPreL:Gain 1'], 4))
    print('Python FC center gain:    ', round(UserEQ.controls(s)['source2:Gain 1'], 6))


if __name__ == '__main__':
    main()
