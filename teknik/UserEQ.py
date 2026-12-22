"""User controls, measured THX 2.0.1.21 enhancement curves, and standard peaking EQ."""
import cmath, copy, json, math, os, shutil, tempfile
from pathlib import Path

FREQUENCIES = [31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
CHANNEL_NAMES = ['FL', 'FR', 'FC', 'LFE', 'RL', 'RR', 'SL', 'SR']
Q = 1.4

# Measured directly against THX Spatial Audio 2.0.1.21 on Windows (level=55 baseline).
# See reference/thx-controls-matrix-findings.md for exact capture data and limits.
THX_REFERENCE_LEVEL = 55.0
BASS_BOOST_CURVE_55 = [5.03, 5.30, 3.62, -0.12, -0.20, -0.05, -0.01, 0.0, 0.0, 0.0]
NORMALIZATION_CURVE_55 = [4.16, 3.17, 2.41, 2.70, 2.76, 1.66, 1.17, 0.90, 1.74, 4.07]
VOCAL_CLARITY_CURVE_55 = [-0.03, -0.03, -0.16, -0.61, -2.03, 5.33, 7.52, 5.35, -1.88, -0.40]
MUSIC_PRESET_GAINS = [6.6, 8.4, 6.7, 3.2, 1.8, 3.0, 4.9, 6.3, 5.8, 2.3]

BUILTIN_PRESETS = {
    'Music (THX Measured)': MUSIC_PRESET_GAINS,
}

BOOL_KEYS = (
    'enabled',
    'auto_headroom',
    'center_reference',
    'spatial_enabled',
    'bass_boost',
    'normalization',
    'vocal_clarity',
)


def defaults():
    return {
        'enabled': True,
        'gains_db': [0.0] * 10,
        'preamp_db': 0.0,
        'auto_headroom': True,
        'center_reference': True,
        'output_gain_db': 0.0,
        'spatial_enabled': True,
        'bass_boost': False,
        'bass_boost_level': 55.0,
        'normalization': False,
        'normalization_level': 55.0,
        'vocal_clarity': False,
        'vocal_clarity_level': 55.0,
        'channel_gains_db': [0.0] * 8,
        'distance': 53.0,
    }


def number(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError('An EQ value is invalid or outside the supported range.')
    return float(value)


def validate(value):
    d = defaults()
    if not isinstance(value, dict):
        raise ValueError('Invalid EQ settings format.')
    # Allow dicts missing only the new v5 keys? No, validate strictly after migration.
    if set(value) != set(d):
        raise ValueError('Invalid EQ settings format.')
    if any(type(value[k]) is not bool for k in BOOL_KEYS):
        raise ValueError('Invalid EQ switch.')
    if not isinstance(value['gains_db'], list) or len(value['gains_db']) != 10:
        raise ValueError('Ten EQ bands are required.')
    if not isinstance(value['channel_gains_db'], list) or len(value['channel_gains_db']) != 8:
        raise ValueError('Eight channel gains are required.')
    return {
        'enabled': value['enabled'],
        'gains_db': [number(v, -12, 12) for v in value['gains_db']],
        'preamp_db': number(value['preamp_db'], -24, 0),
        'auto_headroom': value['auto_headroom'],
        'center_reference': value['center_reference'],
        'output_gain_db': number(value['output_gain_db'], -12, 0),
        'spatial_enabled': value['spatial_enabled'],
        'bass_boost': value['bass_boost'],
        'bass_boost_level': number(value['bass_boost_level'], 0, 100),
        'normalization': value['normalization'],
        'normalization_level': number(value['normalization_level'], 0, 100),
        'vocal_clarity': value['vocal_clarity'],
        'vocal_clarity_level': number(value['vocal_clarity_level'], 0, 100),
        'channel_gains_db': [number(v, -12, 12) for v in value['channel_gains_db']],
        'distance': number(value['distance'], 0, 100),
    }


def effective_gains_db(value):
    """Compose user 10-band EQ with active measured THX enhancement curves.

    Clamped to [-20, +20] dB per band to match PipeWire bq_peaking's hard limit;
    auto_headroom accounts for the full composed response so boosts never clip.
    """
    s = validate(value)
    gains = list(s['gains_db']) if s['enabled'] else [0.0] * 10
    if s['bass_boost'] and s['bass_boost_level'] > 0:
        scale = s['bass_boost_level'] / THX_REFERENCE_LEVEL
        gains = [g + c * scale for g, c in zip(gains, BASS_BOOST_CURVE_55)]
    if s['normalization'] and s['normalization_level'] > 0:
        scale = s['normalization_level'] / THX_REFERENCE_LEVEL
        gains = [g + c * scale for g, c in zip(gains, NORMALIZATION_CURVE_55)]
    if s['vocal_clarity'] and s['vocal_clarity_level'] > 0:
        scale = s['vocal_clarity_level'] / THX_REFERENCE_LEVEL
        gains = [g + c * scale for g, c in zip(gains, VOCAL_CLARITY_CURVE_55)]
    return [max(-20.0, min(20.0, g)) for g in gains]


def distance_surround_trim_db(distance):
    """Real surround-channel trim for the Calibration Distance slider (0..100).

    Note: on Windows THX 2.0.1.21, Distance 53->0 showed no RMS/ILD/lag change;
    here Distance 53 is unity (0.0 dB), closer (<53) lifts surrounds gently up to
    +2.0 dB, and farther (>53) attenuates surrounds gently down to -3.0 dB.
    """
    d = number(distance, 0, 100)
    if d <= 53.0:
        return (53.0 - d) / 53.0 * 2.0
    return -((d - 53.0) / 47.0 * 3.0)


def coefficients(hz, db, rate=48000):
    if db == 0:
        return (1.0, 0.0, 0.0, 0.0, 0.0)
    w = 2 * math.pi * hz / rate
    a = 10 ** (db / 40)
    alpha = math.sin(w) / (2 * Q)
    a0 = 1 + alpha / a
    return ((1 + alpha * a) / a0, -2 * math.cos(w) / a0, (1 - alpha * a) / a0, -2 * math.cos(w) / a0, (1 - alpha / a) / a0)


def response(hz, gains):
    z = cmath.exp(-2j * math.pi * hz / 48000)
    h = 1 + 0j
    for freq, db in zip(FREQUENCIES, gains):
        b0, b1, b2, a1, a2 = coefficients(freq, db)
        h *= (b0 + b1 * z + b2 * z * z) / (1 + a1 * z + a2 * z * z)
    return h


def compensation(value):
    s = validate(value)
    composed = effective_gains_db(s)
    any_active = s['enabled'] or s['bass_boost'] or s['normalization'] or s['vocal_clarity']
    if not any_active:
        return 0.0
    peak = 0.0
    if s['auto_headroom'] and any(v > 0 for v in composed):
        # Loudness-matched headroom: compensate by mean boost across 50 Hz - 12 kHz
        # plus a 1.5 dB safety margin, letting the linked stereo limiter handle transients.
        # Avoids severe volume drop (e.g. -23.5 dB) and sudden loudness spikes on bypass/exit.
        frequencies = [50.0 * (240.0 ** (i / 200.0)) for i in range(201)]
        mean_db = sum(20 * math.log10(abs(response(f, composed))) for f in frequencies) / len(frequencies)
        if mean_db > 0.0:
            peak = min(4.0, math.ceil((mean_db + 1.5) * 10) / 10)
    preamp = s['preamp_db'] if s['enabled'] else 0.0
    return preamp - peak


def controls(value):
    s = validate(value)
    composed = effective_gains_db(s)
    gain = 10 ** (compensation(s) / 20)
    trim = distance_surround_trim_db(s['distance'])

    out = {}
    # Per-channel real DSP calibration gains (FL, FR, FC, LFE, RL, RR, SL, SR)
    for i, ch_db in enumerate(s['channel_gains_db']):
        total_db = ch_db
        if i == 2 and s['center_reference']:
            # Original FC FIR already includes +4 dB; center_reference adds optional +4 dB delta.
            total_db += 4.0
        if i in (4, 5, 6, 7):
            # Apply real Distance trim to surround channels (RL, RR, SL, SR).
            total_db += trim
        out[f'source{i}:Gain 1'] = 10 ** (total_db / 20)

    # Master spatial ON/OFF cross-route (real live bypass inside PipeWire graph)
    wet = 1.0 if s['spatial_enabled'] else 0.0
    dry = 0.0 if s['spatial_enabled'] else 1.0
    for ear in ('L', 'R'):
        out[f'preMix{ear}:Gain 1'] = wet
        out[f'preMix{ear}:Gain 2'] = dry
        out[f'output{ear}:Gain 1'] = 10 ** (s['output_gain_db'] / 20)
        out[f'eqPre{ear}:Gain 1'] = gain
        for i, db in enumerate(composed):
            out[f'eq{ear}{i}:Gain'] = db
    return out


def config_path():
    root = os.environ.get('XDG_CONFIG_HOME', '')
    base = Path(root) if root and Path(root).is_absolute() else Path.home() / '.config'
    return base / 'blackshark-spatial/settings-v4.json'


def load(path):
    path = Path(path)
    if not path.exists() and path.name == 'settings-v4.json':
        for name in ['settings-v3.json', 'settings-v2.json', 'settings.json']:
            if path.with_name(name).exists():
                path = path.with_name(name)
                break
    if not path.exists():
        return {'schema': 5, 'current': defaults(), 'presets': {}}
    if path.stat().st_size > 131072:
        raise ValueError('The settings file is too large.')
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    schema = value.get('schema') if isinstance(value, dict) else None
    if not isinstance(value, dict) or schema not in (1, 2, 3, 4, 5) or 'current' not in value or not isinstance(value.get('presets'), dict) or len(value['presets']) > 30:
        raise ValueError('Invalid settings file.')

    def migrate(setting):
        if not isinstance(setting, dict):
            raise ValueError('Invalid legacy settings format.')
        merged = copy.deepcopy(defaults())
        if schema in (1, 2):
            allowed = {'enabled', 'gains_db', 'preamp_db', 'auto_headroom'}
            if schema == 2:
                allowed.add('center_reference')
            if set(setting) != allowed:
                raise ValueError('Invalid legacy settings format.')
            merged.update(setting)
            merged['output_gain_db'] = 0.0
        elif schema == 3:
            allowed = {'enabled', 'gains_db', 'preamp_db', 'auto_headroom', 'center_reference', 'output_gain_db'}
            if set(setting) != allowed:
                raise ValueError('Invalid legacy settings format.')
            number(setting['output_gain_db'], 0, 12)
            merged.update(setting)
            merged['output_gain_db'] = 0.0
        elif schema == 4:
            allowed = {'enabled', 'gains_db', 'preamp_db', 'auto_headroom', 'center_reference', 'output_gain_db'}
            if set(setting) != allowed:
                raise ValueError('Invalid legacy settings format.')
            merged.update(setting)
        else:
            # schema 5
            merged = setting
        return validate(merged)

    presets = {}
    for name, preset in value['presets'].items():
        presets[profile_name(name)] = migrate(preset)
    return {'schema': 5, 'current': migrate(value['current']), 'presets': presets}


def profile_name(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 40 or any(ord(c) < 32 for c in value):
        raise ValueError('Preset names must contain 1–40 characters.')
    return value.strip()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, allow_nan=False, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def save(path, document):
    current = validate(document['current'])
    presets = {profile_name(k): validate(v) for k, v in document['presets'].items()}
    if len(presets) > 30:
        raise ValueError('Up to 30 presets can be saved.')
    path = Path(path)
    backup = None
    if path.exists():
        try:
            load(path)
        except ValueError:
            with path.open('rb') as source:
                fd, name = tempfile.mkstemp(prefix=path.name + '.okunamadi-', suffix='.bak', dir=path.parent)
                backup = Path(name)
                try:
                    with os.fdopen(fd, 'wb') as target:
                        shutil.copyfileobj(source, target)
                        target.flush()
                        os.fsync(target.fileno())
                except Exception:
                    backup.unlink(missing_ok=True)
                    raise
    atomic_json(path, {'schema': 5, 'current': current, 'presets': presets})
    return backup
