"""One persistent low-level 8-channel (7.1) session with qualification and held-out data.

Channel order (Windows mask 0x63f, matches Ozix contract):
  0: FL, 1: FR, 2: FC, 3: LFE, 4: BL(RL), 5: BR(RR), 6: SL, 7: SR

Never opens a microphone or changes system settings. No FIR is fitted here.
"""
from route_probe import ROOT, np, pa, wav, sha, write_json
from inspect_environment import endpoint_snapshot
from analyze_route import lag
from investigate_repeatability import norm_error
import time, datetime, argparse

RATE = 48000
CHANNELS = 8
CH_NAMES = ['FL', 'FR', 'FC', 'LFE', 'RL', 'RR', 'SL', 'SR']
# 8 channels * 0.5 s burst + 0.25 s gap = 6.0 s = 288000 frames (multiple of 480)
SLOT = 36000       # 0.75 s per channel (0.5 s active + 0.25 s silence)
ACTIVE = 24000     # 0.5 s active
PERIOD = SLOT * CHANNELS  # 288000 frames
LEVEL = 10 ** (-60 / 20)


def gate():
    rng = np.random.default_rng(20261223)
    x = np.zeros((PERIOD, CHANNELS), dtype=np.float32)
    for ch in range(CHANNELS):
        s = ch * SLOT + 2400  # 50 ms lead inside slot
        if ch == 3:
            # Band-limit LFE probe to 20-120 Hz? Use broadband noise so any lowpass shows up cleanly.
            x[s:s + ACTIVE, ch] = rng.uniform(-LEVEL, LEVEL, ACTIVE)
        else:
            x[s:s + ACTIVE, ch] = rng.uniform(-LEVEL, LEVEL, ACTIVE)
    return x


def corpus():
    blocks = []
    segments = []
    pos = 0

    def add(name, x, **extra):
        nonlocal pos
        blocks.append(x.astype('<f4'))
        segments.append({'name': name, 'start': pos, 'frames': len(x), **extra})
        pos += len(x)

    silence = lambda seconds: np.zeros((int(RATE * seconds), CHANNELS), dtype=np.float32)

    g = gate()
    add('pre_gate', np.tile(g, (3, 1)), period=PERIOD)
    add('settle_before_train', silence(1))

    # Periodic random-phase broadband excitation per channel; 480-frame aligned.
    n = 61440  # 128 * 480
    rng = np.random.default_rng(73192)
    for ch in range(CHANNELS):
        spectrum = np.exp(1j * rng.uniform(-np.pi, np.pi, n // 2 + 1))
        spectrum[[0, -1]] = 0
        z = np.fft.irfft(spectrum, n)
        z *= LEVEL / np.max(np.abs(z))
        x = np.zeros((n * 5, CHANNELS), dtype=np.float32)  # 2 settle + 3 averaged
        x[:, ch] = np.tile(z, 5)
        add(f'train_{ch}', x, period=n, repeats=5, input_channel=ch, channel_name=CH_NAMES[ch])
        add(f'train_tail_{ch}', silence(0.5))

    add('middle_gate', np.tile(g, (3, 1)), period=PERIOD)
    add('settle_before_validation', silence(1))

    # Held-out 1: simultaneous 8-channel noise (scaled down so peak stays near -60 dBFS)
    rng = np.random.default_rng(990183)
    x = silence(5)
    x[24000:216000] = rng.uniform(-LEVEL * 0.5, LEVEL * 0.5, (192000, CHANNELS))
    add('heldout_noise_8ch', x, seed=990183)

    # Held-out 2: simultaneous staggered log sweeps across all 8 channels
    t = np.arange(RATE * 4) / RATE
    f0, f1 = 20, 20000
    phase = 2 * np.pi * f0 * 4 / np.log(f1 / f0) * (np.exp(t / 4 * np.log(f1 / f0)) - 1)
    x = silence(5)
    for ch in range(CHANNELS):
        if ch == 3:
            # LFE sweep 20-200 Hz
            fl0, fl1 = 20, 200
            ph_l = 2 * np.pi * fl0 * 4 / np.log(fl1 / fl0) * (np.exp(t / 4 * np.log(fl1 / fl0)) - 1)
            x[24000:216000, ch] = LEVEL * 0.4 * np.sin(ph_l + ch * 0.31)
        else:
            x[24000:216000, ch] = LEVEL * 0.35 * np.sin((phase if ch % 2 == 0 else phase[::-1]) + ch * 0.47)
    add('heldout_sweep_8ch', x)

    add('final_gate', np.tile(g, (3, 1)), period=PERIOD)
    add('final_tail', silence(1))

    assert all(s['start'] % 480 == 0 and s['frames'] % 480 == 0 for s in segments)
    return np.concatenate(blocks), segments


def qualify(data):
    g = gate()
    offset = lag(data[:PERIOD + 24000, 0], g[:, 0]) % PERIOD
    cycles = [data[offset + i * PERIOD:offset + (i + 1) * PERIOD] for i in range(3)]
    if any(len(x) != PERIOD for x in cycles):
        return {'accepted': False, 'reason': 'incomplete'}
    errors = [norm_error(x, cycles[0]) for x in cycles[1:]]
    rep = cycles[-1]
    fl = np.sqrt(np.mean(rep[0 * SLOT + 5400:0 * SLOT + 23400] ** 2, axis=0))
    fr = np.sqrt(np.mean(rep[1 * SLOT + 5400:1 * SLOT + 23400] ** 2, axis=0))
    lfe = np.sqrt(np.mean(rep[3 * SLOT + 5400:3 * SLOT + 23400] ** 2, axis=0))
    cross = [float(fl[1] / max(fl[0], 1e-20)), float(fr[0] / max(fr[1], 1e-20))]
    lfe_ratio = float(np.max(lfe) / max(fl[0], 1e-20))
    accepted = bool(min(cross) > 0.03 and lfe_ratio > 0.01 and max(errors) < 0.005 and np.max(np.abs(data)) < 0.05)
    return {
        'accepted': accepted,
        'repeat_errors': errors,
        'cross_ear_ratios': cross,
        'lfe_to_fl_ratio': lfe_ratio,
        'offset': int(offset),
        'thresholds': {
            'minimum_cross_ear_ratio': 0.03,
            'minimum_lfe_to_fl_ratio': 0.01,
            'maximum_repeat_error': 0.005,
            'maximum_peak': 0.05,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('label')
    parser.add_argument('--no-warmup', action='store_true')
    args = parser.parse_args()
    label = args.label
    if not label.replace('_', '').isalnum():
        parser.error('Invalid label')
    path = ROOT / 'captures' / f'{label}_physical.wav'
    if path.exists():
        raise RuntimeError('Capture already exists')

    measured, segments = corpus()
    if args.no_warmup:
        warmup_frames = 0
        plan = measured
    else:
        # Short warmup: one pre_gate + all training noise once (not full double corpus to keep duration reasonable)
        warmup_frames = len(measured)
        plan = np.concatenate((measured, measured))
        segments = [{**s, 'start': s['start'] + warmup_frames} for s in segments]

    g = gate()
    before = endpoint_snapshot()
    records = []
    emitted = []
    flags = []
    state = {'phase': 'qualify', 'pos': 0, 'output_frames': 0}
    report = {}

    def record(data, frames, timing, status):
        records.append(data)
        if status:
            flags.append({'kind': 'capture', 'status': status})
        return None, pa.paContinue

    def play(data, frames, timing, status):
        if state.pop('switch_requested', False):
            state.update(phase='schedule', pos=0)
        phase = state['phase']
        pos = state['pos']
        if phase == 'qualify':
            x = g[(np.arange(frames) + pos) % len(g)]
        else:
            if 'schedule_start_output_frame' not in state:
                state['schedule_start_output_frame'] = state['output_frames']
            x = np.zeros((frames, CHANNELS), dtype=np.float32)
            available = max(0, min(frames, len(plan) - pos))
            if available:
                x[:available] = plan[pos:pos + available]
        raw = x.astype('<f4').tobytes()
        emitted.append(raw)
        state['pos'] = pos + frames
        state['output_frames'] += frames
        if status:
            flags.append({'kind': 'render', 'status': status})
        return raw, pa.paContinue

    print(f"Plan duration: {len(plan)/RATE:.1f} s (warmup={warmup_frames/RATE:.1f} s)", flush=True)
    with pa.PyAudio() as audio:
        devices = list(audio.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI))
        render = next(d for d in devices if d['name'] == 'Speakers (THX Spatial)' and not d['isLoopbackDevice'])
        capture = next(d for d in devices if d['name'] == 'Headphones (Razer Hammerhead V3) [Loopback]' and d['isLoopbackDevice'])
        inp = audio.open(format=pa.paFloat32, channels=2, rate=RATE, input=True,
                         input_device_index=capture['index'], frames_per_buffer=480, stream_callback=record)
        out = None
        try:
            out = audio.open(format=pa.paFloat32, channels=CHANNELS, rate=RATE, output=True,
                             output_device_index=render['index'], frames_per_buffer=480, stream_callback=play)
            deadline = time.monotonic() + 120
            while True:
                time.sleep(3)
                data = np.frombuffer(b''.join(records), dtype='<f4').reshape(-1, 2)
                if len(data) < PERIOD * 4:
                    continue
                q = qualify(data[-PERIOD * 4:])
                report = {'phase': 'qualification', 'gate': q, 'flags': flags}
                write_json(ROOT / f'{label}-state.json', report)
                if q['accepted'] and not flags:
                    print("Qualified!", q, flush=True)
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError(f'Unable to qualify active stable 8ch spatial state: {q}')
            state['switch_requested'] = True
            while state['phase'] != 'schedule':
                time.sleep(0.01)
            while state['pos'] < len(plan):
                time.sleep(2)
                write_json(ROOT / f'{label}-state.json', {
                    'phase': 'locked_acquisition',
                    'seconds': state['pos'] / RATE,
                    'total_seconds': len(plan) / RATE,
                })
            time.sleep(1)
        finally:
            if out:
                out.stop_stream()
                out.close()
            inp.stop_stream()
            inp.close()

    after = endpoint_snapshot()
    data = np.frombuffer(b''.join(records), dtype='<f4').reshape(-1, 2)
    source = np.frombuffer(b''.join(emitted), dtype='<f4').reshape(-1, CHANNELS)
    source_path = ROOT / 'probes' / f'{label}_source.wav'
    wav(source_path, source, 0x63f)
    wav(path, data, 0x3)
    meta = {
        'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'sha256': sha(path),
        'source_file': source_path.name,
        'source_sha256': sha(source_path),
        'rate': RATE,
        'format': 'float32',
        'channel_mask': '0x63f',
        'channel_names': CH_NAMES,
        'requested_input_channels': CHANNELS,
        'source_peak': float(np.abs(source).max()),
        'peak': float(np.abs(data).max()),
        'clipping_samples': int(np.count_nonzero(np.abs(data) >= 1)),
        'flags': flags,
        'render': render,
        'capture': capture,
        'endpoints_before': before,
        'endpoints_after': after,
        'initial_qualification': report,
        'schedule_start_output_frame': state['schedule_start_output_frame'],
        'segments': segments,
        'warmup_frames': warmup_frames,
        'training_seed': 73192,
        'gate_seed': 20261223,
        'heldout_noise_seed': 990183,
    }
    write_json(path.with_suffix('.json'), meta)
    write_json(ROOT / f'{label}-state.json', {'phase': 'captured', 'peak': meta['peak'], 'frames': len(data)})
    print('Captured', label, meta['peak'], flags, flush=True)


if __name__ == '__main__':
    main()
