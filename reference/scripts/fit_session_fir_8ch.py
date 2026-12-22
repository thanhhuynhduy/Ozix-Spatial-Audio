"""Session-qualified 8x2 FIR identification and untouched held-out prediction."""
from fir_session_8ch import ROOT, np, PERIOD, SLOT, CHANNELS, CH_NAMES, corpus
from route_probe import write_json, sha, wav
from analyze_route import read_wav, lag
from investigate_repeatability import norm_error
import json, argparse

TAPS = 16384
PREFIX = 1024


def identify(source, y, segments, origin):
    h = np.zeros((TAPS, 2, CHANNELS))
    tails = []
    for s in segments:
        if not s['name'].startswith('train_') or 'period' not in s:
            continue
        n = s['period']
        start = origin + s['start']
        ch = s['input_channel']
        repeats = s['repeats']
        x = source[start:start + n, ch]
        # Discard first 2 settling periods; average remaining periods.
        ys = np.mean([y[start + i * n:start + (i + 1) * n] for i in range(2, repeats)], axis=0)
        X = np.fft.rfft(x)
        Y = np.fft.rfft(ys, axis=0)
        power = np.abs(X) ** 2
        valid = power > np.max(power) * 1e-12
        H = np.zeros_like(Y)
        H[valid] = Y[valid] * np.conj(X[valid, None]) / (power[valid, None] + np.max(power) * 1e-12)
        H[0] = (4 * H[1] - 6 * H[2] + 4 * H[3] - H[4]).real
        H[-1] = (4 * H[-2] - 6 * H[-3] + 4 * H[-4] - H[-5]).real
        impulse = np.fft.irfft(H, n, axis=0)
        h[:, :, ch] = impulse[:TAPS]
        tails.append({
            'channel': ch,
            'name': CH_NAMES[ch],
            'discarded_energy_fraction': float(np.sum(impulse[TAPS:] ** 2) / max(np.sum(impulse ** 2), 1e-30)),
        })
    return h, tails


def predict(source, h, start, frames):
    first = start - (len(h) - 1)
    x = source[max(first, 0):start + frames]
    if first < 0:
        x = np.pad(x, ((-first, 0), (0, 0)))
    n = 1 << (len(x) + len(h) - 2).bit_length()
    X = np.fft.rfft(x, n, axis=0)
    H = np.fft.rfft(h, n, axis=0)
    y = np.fft.irfft(np.sum(X[:, None, :] * H, axis=2), n, axis=0)
    return y[len(h) - 1:len(h) - 1 + frames]


def gate_check(y, segments, origin):
    results = []
    reference = None
    for s in segments:
        if not s['name'].endswith('gate'):
            continue
        start = origin + s['start']
        cycles = [y[start + i * PERIOD:start + (i + 1) * PERIOD] for i in range(3)]
        rep = cycles[1]
        if reference is None:
            reference = rep
        fl = np.sqrt(np.mean(rep[0 * SLOT + 5400:0 * SLOT + 23400] ** 2, axis=0))
        fr = np.sqrt(np.mean(rep[1 * SLOT + 5400:1 * SLOT + 23400] ** 2, axis=0))
        lfe = np.sqrt(np.mean(rep[3 * SLOT + 5400:3 * SLOT + 23400] ** 2, axis=0))
        cross = [float(fl[1] / max(fl[0], 1e-20)), float(fr[0] / max(fr[1], 1e-20))]
        lfe_ratio = float(np.max(lfe) / max(fl[0], 1e-20))
        repeat = norm_error(cycles[2], cycles[1])
        drift = norm_error(rep, reference)
        results.append({
            'name': s['name'],
            'repeat_error': repeat,
            'error_vs_pre_gate': drift,
            'cross_ear_ratios': cross,
            'lfe_to_fl_ratio': lfe_ratio,
            'accepted': bool(repeat < 0.005 and drift < 0.005 and min(cross) > 0.03 and lfe_ratio > 0.01),
        })
    return results


def self_test():
    plan, segments = corpus()
    h = np.zeros((TAPS, 2, CHANNELS))
    for ch in range(CHANNELS):
        h[PREFIX + ch * 3, 0, ch] = 0.5 / (1 + 0.1 * ch)
        h[PREFIX + ch * 3 + 7, 1, ch] = 0.35 / (1 + 0.1 * ch)
    y = predict(np.pad(plan, ((TAPS - 1, 0), (0, 0))), h, TAPS - 1, len(plan))
    checks = gate_check(y, segments, 0)
    assert all(c['accepted'] for c in checks), checks
    fitted, _ = identify(plan, y, segments, 0)
    errors = []
    for s in segments:
        if s['name'].startswith('heldout'):
            pred = predict(plan, fitted, s['start'], s['frames'])
            errors.append(norm_error(pred, y[s['start']:s['start'] + s['frames']]))
    assert max(errors) < 0.002, errors
    print('8ch synthetic self-test PASSED, held-out errors:', [f'{e*100:.6f}%' for e in errors])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('label', nargs='?')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return

    path = ROOT / 'captures' / f'{args.label}_physical.wav'
    meta = json.loads(path.with_suffix('.json').read_text())
    source_path = ROOT / 'probes' / meta['source_file']
    source = read_wav(source_path)
    data = read_wav(path)
    assert sha(path) == meta['sha256'] and sha(source_path) == meta['source_sha256']

    # Use second qualification period to skip any stream-open transient.
    peak_lag = lag(data[PERIOD:PERIOD * 2 + 48000, 0], source[PERIOD:PERIOD * 2, 0])
    offset = peak_lag - PREFIX
    y = data[offset:] if offset >= 0 else np.pad(data, ((-offset, 0), (0, 0)))
    origin = meta['schedule_start_output_frame']
    segments = meta['segments']

    measured_start = origin + int(meta.get('warmup_frames', 0))
    schedule_peak = float(np.abs(y[measured_start:]).max())
    checks = gate_check(y, segments, origin)
    accepted = (
        all(c['accepted'] for c in checks)
        and not meta['flags']
        and meta['endpoints_before'] == meta['endpoints_after']
        and schedule_peak < 0.05
    )
    report = {
        'capture_sha256': sha(path),
        'source_sha256': sha(source_path),
        'recorder_alignment_frames': int(offset),
        'intentional_model_prefix_frames': PREFIX,
        'full_capture_peak': float(meta['peak']),
        'schedule_peak': schedule_peak,
        'gate_checks': checks,
        'tap_count': TAPS,
        'sample_rate': 48000,
        'channel_names': CH_NAMES,
        'channel_mask': '0x63f',
        'qualified': accepted,
    }
    if not accepted:
        write_json(ROOT / f'{args.label}-fir-report.json', report)
        print(json.dumps(report, indent=2))
        return

    h, tails = identify(source, y, segments, origin)
    report['truncation'] = tails
    report['heldout'] = []
    for s in segments:
        if not s['name'].startswith('heldout'):
            continue
        start, frames = origin + s['start'], s['frames']
        pred = predict(source, h, start, frames)
        actual = y[start:start + frames]
        report['heldout'].append({
            'name': s['name'],
            'relative_error': norm_error(pred, actual),
            'per_ear_relative_error': [norm_error(pred[:, i], actual[:, i]) for i in range(2)],
            'maximum_absolute_error': float(np.abs(pred - actual).max()),
        })

    # Also summarize per-channel ear RMS and ITD/ILD from impulse responses
    summary = []
    for ch in range(CHANNELS):
        l_idx = int(np.argmax(np.abs(h[:, 0, ch])))
        r_idx = int(np.argmax(np.abs(h[:, 1, ch])))
        l_rms = float(np.sqrt(np.mean(h[:, 0, ch] ** 2)))
        r_rms = float(np.sqrt(np.mean(h[:, 1, ch] ** 2)))
        summary.append({
            'channel': ch,
            'name': CH_NAMES[ch],
            'left_peak_tap': l_idx,
            'right_peak_tap': r_idx,
            'itd_frames_R_minus_L': r_idx - l_idx,
            'left_rms': l_rms,
            'right_rms': r_rms,
            'ild_db_L_minus_R': float(20 * np.log10(max(l_rms, 1e-20) / max(r_rms, 1e-20))),
        })
    report['channel_summary'] = summary

    folder = ROOT / 'models'
    folder.mkdir(exist_ok=True)
    model_path = folder / f'{args.label}_8x2.npz'
    np.savez(model_path, fir=h, sample_rate=48000, prefix_frames=PREFIX, channel_names=CH_NAMES)
    report['model'] = {
        'file': str(model_path.relative_to(ROOT)),
        'sha256': sha(model_path),
        'array_order': 'tap, output ear [L,R], input [FL,FR,FC,LFE,RL,RR,SL,SR]',
    }
    for ch in range(CHANNELS):
        wav(folder / f'{args.label}_{CH_NAMES[ch]}.wav', h[:, :, ch], 0x3)

    write_json(ROOT / f'{args.label}-fir-report.json', report)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
