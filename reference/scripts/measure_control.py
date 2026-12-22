"""Fast, deterministic THX control measurement probe (EQ, dynamics, calibration, mic).

Never modifies system volume, default endpoints, or Razer settings.
Max playback level is capped at -30 dBFS for linear/dynamics safety.
"""
import argparse, datetime, json, time
from pathlib import Path
from route_probe import ROOT, np, pa, wav, sha, write_json
from inspect_environment import endpoint_snapshot
from analyze_route import read_wav, lag

RATE = 48000
EQ_CENTERS = [31.25, 62.5, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
CH_NAMES = ['FL', 'FR', 'FC', 'LFE', 'RL', 'RR', 'SL', 'SR']


def make_eq_probe(channels=2, peak_dbfs=-36.0):
    """0.5 s silence + 2.0 s broadband noise + 0.5 s silence (3.0 s total)."""
    level = 10 ** (peak_dbfs / 20.0)
    rng = np.random.default_rng(20261224)
    lead = np.zeros((RATE // 2, channels), dtype=np.float32)
    noise = rng.uniform(-level, level, (RATE * 2, channels)).astype(np.float32)
    tail = np.zeros((RATE // 2, channels), dtype=np.float32)
    return np.concatenate([lead, noise, tail])


def make_dynamics_probe(peak_dbfs=-30.0):
    """Stepped stereo broadband bursts at -60, -48, -36, -30 dBFS (6.0 s total)."""
    rng = np.random.default_rng(20261225)
    parts = [np.zeros((RATE // 2, 2), dtype=np.float32)]
    levels_db = [-60.0, -48.0, -36.0, peak_dbfs]
    slots = []
    pos = RATE // 2
    for db in levels_db:
        lvl = 10 ** (db / 20.0)
        burst = rng.uniform(-lvl, lvl, (RATE, 2)).astype(np.float32)
        gap = np.zeros((RATE // 4, 2), dtype=np.float32)
        parts.extend([burst, gap])
        slots.append({'level_dbfs': db, 'start': pos, 'frames': RATE})
        pos += RATE + RATE // 4
    parts.append(np.zeros((RATE // 2, 2), dtype=np.float32))
    return np.concatenate(parts), slots


def make_8ch_slot_probe(peak_dbfs=-42.0):
    """Isolated 8-channel noise bursts (0.5 s active + 0.25 s gap = 6.0 s) preceded by 1 s lead."""
    level = 10 ** (peak_dbfs / 20.0)
    rng = np.random.default_rng(20261226)
    lead = RATE // 2
    slot = 36000
    active = 24000
    total = lead + slot * 8 + RATE // 2
    x = np.zeros((total, 8), dtype=np.float32)
    slots = []
    for ch in range(8):
        s = lead + ch * slot + 2400
        x[s:s + active, ch] = rng.uniform(-level, level, active)
        slots.append({'channel': ch, 'name': CH_NAMES[ch], 'start': s, 'frames': active})
    return x, slots


def band_rms_db(sig, rate=RATE):
    """10-band octave-ish RMS in dBFS (one value per EQ center)."""
    mono = np.sqrt(np.mean(np.abs(np.fft.rfft(sig, axis=0)) ** 2, axis=1))
    freqs = np.fft.rfftfreq(len(sig), 1.0 / rate)
    out = {}
    for f in EQ_CENTERS:
        lo, hi = f / np.sqrt(2), f * np.sqrt(2)
        m = (freqs >= lo) & (freqs < hi)
        val = float(np.sqrt(np.mean(mono[m] ** 2))) if np.any(m) else 0.0
        out[str(int(round(f)))] = float(20 * np.log10(max(val, 1e-12)))
    return out


def capture_playback(source, channels, mask):
    before = endpoint_snapshot()
    records = []
    flags = []
    pos = [0]

    def record(data, frames, timing, status):
        records.append(data)
        if status:
            flags.append({'kind': 'capture', 'status': status})
        return None, pa.paContinue

    def play(data, frames, timing, status):
        p = pos[0]
        x = np.zeros((frames, channels), dtype=np.float32)
        avail = max(0, min(frames, len(source) - p))
        if avail:
            x[:avail] = source[p:p + avail]
        pos[0] = p + frames
        if status:
            flags.append({'kind': 'render', 'status': status})
        return x.astype('<f4').tobytes(), pa.paContinue

    with pa.PyAudio() as audio:
        devices = list(audio.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI))
        render = next(d for d in devices if d['name'] == 'Speakers (THX Spatial)' and not d['isLoopbackDevice'])
        capture = next(d for d in devices if d['name'] == 'Headphones (Razer Hammerhead V3) [Loopback]' and d['isLoopbackDevice'])
        inp = audio.open(format=pa.paFloat32, channels=2, rate=RATE, input=True,
                         input_device_index=capture['index'], frames_per_buffer=480, stream_callback=record)
        out = audio.open(format=pa.paFloat32, channels=channels, rate=RATE, output=True,
                         output_device_index=render['index'], frames_per_buffer=480, stream_callback=play)
        try:
            while pos[0] < len(source):
                time.sleep(0.1)
            time.sleep(0.6)
        finally:
            out.stop_stream(); out.close()
            inp.stop_stream(); inp.close()

    after = endpoint_snapshot()
    data = np.frombuffer(b''.join(records), dtype='<f4').reshape(-1, 2)
    return data, flags, before, after, render, capture


def capture_mic(seconds=5.0):
    """Explicit opt-in microphone capture (Hammerhead V3 input only, no playback)."""
    records = []
    flags = []

    def record(data, frames, timing, status):
        records.append(data)
        if status:
            flags.append({'kind': 'mic_capture', 'status': status})
        return None, pa.paContinue

    with pa.PyAudio() as audio:
        devices = list(audio.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI))
        mics = [d for d in devices if not d['isLoopbackDevice'] and d['maxInputChannels'] > 0 and 'Hammerhead' in d['name']]
        if not mics:
            raise RuntimeError('No Hammerhead WASAPI microphone endpoint found')
        mic = mics[0]
        ch = min(2, int(mic['maxInputChannels']))
        sr = int(mic['defaultSampleRate'])
        inp = audio.open(format=pa.paFloat32, channels=ch, rate=sr, input=True,
                         input_device_index=mic['index'], frames_per_buffer=480, stream_callback=record)
        try:
            time.sleep(seconds)
        finally:
            inp.stop_stream(); inp.close()
    data = np.frombuffer(b''.join(records), dtype='<f4').reshape(-1, ch)
    return data, sr, ch, flags, mic


def compare_to_baseline(label, cur_meta, base_label):
    bp = ROOT / f'captures/ctrl_{base_label}.json'
    if not bp.exists():
        return None
    bm = json.loads(bp.read_text())
    if bm['mode'] != cur_meta['mode']:
        return {'note': f'mode mismatch vs {base_label}'}
    diff = {}
    if 'band_db' in cur_meta and 'band_db' in bm:
        diff['band_delta_db'] = {k: round(cur_meta['band_db'][k] - bm['band_db'][k], 3) for k in cur_meta['band_db']}
    if 'level_steps' in cur_meta and 'level_steps' in bm:
        diff['level_delta_db'] = [
            {'level_dbfs': a['level_dbfs'], 'gain_delta_db': round(a['out_rms_db'] - b['out_rms_db'], 3)}
            for a, b in zip(cur_meta['level_steps'], bm['level_steps'])
        ]
    if 'channels' in cur_meta and 'channels' in bm:
        diff['channel_delta_db'] = {
            a['name']: {
                'L_db': round(a['left_db'] - b['left_db'], 3),
                'R_db': round(a['right_db'] - b['right_db'], 3),
            }
            for a, b in zip(cur_meta['channels'], bm['channels'])
        }
    return diff


def main():
    p = argparse.ArgumentParser()
    p.add_argument('label', help='Unique short name, e.g. baseline, eq_music, bass_on, norm_on, vocal_on')
    p.add_argument('--mode', choices=['eq', 'dynamics', '8ch', 'mic'], default='eq')
    p.add_argument('--compare', default='baseline', help='Baseline label to diff against')
    p.add_argument('--peak-dbfs', type=float, default=-36.0)
    p.add_argument('--mic-seconds', type=float, default=5.0)
    args = p.parse_args()

    if not args.label.replace('_', '').isalnum():
        p.error('Invalid label')
    if args.mode != 'mic' and not (-90.0 <= args.peak_dbfs <= -30.0):
        p.error('--peak-dbfs must be in [-90, -30]')

    out_wav = ROOT / f'captures/ctrl_{args.label}.wav'
    out_json = ROOT / f'captures/ctrl_{args.label}.json'
    if out_wav.exists():
        raise RuntimeError(f'{out_wav} already exists; pick a new label')

    meta = {
        'label': args.label,
        'mode': args.mode,
        'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }

    if args.mode == 'mic':
        data, sr, ch, flags, mic = capture_mic(args.mic_seconds)
        wav(out_wav, data if ch == 2 else np.repeat(data, 2, axis=1), 0x3)
        rms = float(np.sqrt(np.mean(data ** 2)))
        meta.update({
            'sha256': sha(out_wav),
            'rate': sr,
            'channels': ch,
            'peak': float(np.abs(data).max()),
            'rms_dbfs': float(20 * np.log10(max(rms, 1e-12))),
            'flags': flags,
            'mic': mic,
        })
        write_json(out_json, meta)
        print(json.dumps({'label': args.label, 'mode': 'mic', 'rate': sr, 'channels': ch,
                          'peak': meta['peak'], 'rms_dbfs': meta['rms_dbfs'], 'flags': flags}, indent=2))
        return

    if args.mode == 'eq':
        src = make_eq_probe(2, args.peak_dbfs)
        data, flags, before, after, render, capture = capture_playback(src, 2, 0x3)
        offset = lag(data[:, 0], src[:, 0])
        aligned = data[max(0, offset):max(0, offset) + len(src)]
        active = aligned[RATE // 2 + 2400:RATE // 2 + RATE * 2 - 2400]
        bands = band_rms_db(active)
        rms = float(np.sqrt(np.mean(active ** 2)))
        meta.update({'band_db': bands, 'active_rms_dbfs': float(20 * np.log10(max(rms, 1e-12))), 'offset_frames': int(offset)})

    elif args.mode == 'dynamics':
        src, slots = make_dynamics_probe(min(args.peak_dbfs, -30.0))
        data, flags, before, after, render, capture = capture_playback(src, 2, 0x3)
        offset = lag(data[:, 0], src[:, 0])
        aligned = data[max(0, offset):max(0, offset) + len(src)]
        steps = []
        for s in slots:
            seg = aligned[s['start'] + 4800:s['start'] + s['frames'] - 4800]
            rms = float(np.sqrt(np.mean(seg ** 2)))
            in_rms = float(np.sqrt(np.mean(src[s['start'] + 4800:s['start'] + s['frames'] - 4800] ** 2)))
            steps.append({
                'level_dbfs': s['level_dbfs'],
                'in_rms_db': float(20 * np.log10(max(in_rms, 1e-12))),
                'out_rms_db': float(20 * np.log10(max(rms, 1e-12))),
                'gain_db': float(20 * np.log10(max(rms, 1e-12) / max(in_rms, 1e-12))),
            })
        # Also report 10-band response of the -36 dBFS burst (slot 2)
        s2 = slots[2]
        bands = band_rms_db(aligned[s2['start'] + 4800:s2['start'] + s2['frames'] - 4800])
        meta.update({'level_steps': steps, 'band_db': bands, 'offset_frames': int(offset)})

    elif args.mode == '8ch':
        src, slots = make_8ch_slot_probe(args.peak_dbfs)
        data, flags, before, after, render, capture = capture_playback(src, 8, 0x63f)
        offset = lag(data[:, 0], src[:, 0])
        aligned = data[max(0, offset):max(0, offset) + len(src)]
        ch_rows = []
        for s in slots:
            seg = aligned[s['start'] + 2400:s['start'] + s['frames'] - 2400]
            l_rms = float(np.sqrt(np.mean(seg[:, 0] ** 2)))
            r_rms = float(np.sqrt(np.mean(seg[:, 1] ** 2)))
            ch_rows.append({
                'channel': s['channel'],
                'name': s['name'],
                'left_db': float(20 * np.log10(max(l_rms, 1e-12))),
                'right_db': float(20 * np.log10(max(r_rms, 1e-12))),
                'ild_db': float(20 * np.log10(max(l_rms, 1e-12) / max(r_rms, 1e-12))),
            })
        meta.update({'channels': ch_rows, 'offset_frames': int(offset)})

    wav(out_wav, data, 0x3)
    meta.update({
        'sha256': sha(out_wav),
        'peak': float(np.abs(data).max()),
        'clipping_samples': int(np.count_nonzero(np.abs(data) >= 1)),
        'flags': flags,
        'endpoints_unchanged': before == after,
        'render': render,
        'capture': capture,
    })
    if args.label != args.compare:
        delta = compare_to_baseline(args.label, meta, args.compare)
        if delta is not None:
            meta['delta_vs_' + args.compare] = delta
    write_json(out_json, meta)
    print(json.dumps({k: v for k, v in meta.items() if k not in ('render', 'capture', 'sha256')}, indent=2))


if __name__ == '__main__':
    main()
