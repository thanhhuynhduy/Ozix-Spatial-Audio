"""Inspect gate drift and per-period training stability in an 8ch capture."""
import argparse, json
from fit_session_fir_8ch import ROOT, np, PERIOD, PREFIX, CH_NAMES, SLOT, identify, predict
from analyze_route import read_wav, lag
from investigate_repeatability import norm_error


def main():
    p = argparse.ArgumentParser()
    p.add_argument('label')
    args = p.parse_args()

    m = json.loads((ROOT / f'captures/{args.label}_physical.json').read_text())
    x = read_wav(ROOT / 'probes' / m['source_file'])
    d = read_wav(ROOT / f'captures/{args.label}_physical.wav')
    offset = lag(d[PERIOD:PERIOD * 2 + 48000, 0], x[PERIOD:PERIOD * 2, 0]) - PREFIX
    y = d[offset:]
    origin = m['schedule_start_output_frame']
    print(f'=== {args.label} offset={offset} ===')

    gates = {}
    for s in m['segments']:
        if s['name'].endswith('gate'):
            st = origin + s['start']
            cyc = [y[st + i * PERIOD:st + (i + 1) * PERIOD] for i in range(3)]
            gates[s['name']] = cyc[1]
            # Check per-channel RMS in cycle 1
            ch_rms = [float(np.sqrt(np.mean(cyc[1][c * SLOT + 5400:c * SLOT + 23400] ** 2))) for c in range(8)]
            print(f"{s['name']:12s} rep_err={norm_error(cyc[2], cyc[1])*100:.4f}% | ch_rms=" + ' '.join(f'{r:.5f}' for r in ch_rms))

    if 'middle_gate' in gates and 'final_gate' in gates:
        print(f"middle vs final: {norm_error(gates['final_gate'], gates['middle_gate'])*100:.5f}%")
        print(f"pre vs middle  : {norm_error(gates['middle_gate'], gates['pre_gate'])*100:.5f}%")
        # Check fractional lag / gain between pre and middle
        pm_lag = lag(gates['middle_gate'][:, 0], gates['pre_gate'][:, 0])
        print(f"pre vs middle integer lag: {pm_lag:+d} frames")
        if pm_lag == 0:
            ratio = float(np.linalg.norm(gates['middle_gate']) / np.linalg.norm(gates['pre_gate']))
            print(f"pre vs middle RMS ratio: {ratio:.5f}")

    print('\n--- Training period stability (vs last period) ---')
    for s in m['segments']:
        if s['name'].startswith('train_') and 'period' in s:
            st = origin + s['start']
            n = s['period']
            segs = [y[st + i * n:st + (i + 1) * n] for i in range(s['repeats'])]
            errs = [norm_error(segs[i], segs[-1]) * 100 for i in range(s['repeats'] - 1)]
            print(f"{s['name']:8s} ({CH_NAMES[s['input_channel']]:3s}): " + '  '.join(f'p{i}:{e:.3f}%' for i, e in enumerate(errs)))

    # Try diagnostic FIR fit from train_0..7 and check heldout errors
    h, tails = identify(x, y, m['segments'], origin)
    print('\n--- Diagnostic held-out prediction (even though gate failed) ---')
    for s in m['segments']:
        if s['name'].startswith('heldout'):
            st, fr = origin + s['start'], s['frames']
            pred = predict(x, h, st, fr)
            actual = y[st:st + fr]
            print(f"  {s['name']:20s}: {norm_error(pred, actual)*100:.4f}%")


if __name__ == '__main__':
    main()
