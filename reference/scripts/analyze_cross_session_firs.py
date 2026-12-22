"""Offline comparison of session-fitted 2x2 FIRs across thx_fir03..06.

Does not overwrite existing models or reports. Outputs thx-cross-session-fir-diff.json.
"""
from fit_session_fir import ROOT, np, PERIOD, PREFIX, identify, predict
from validate_frozen_fir import load
from investigate_repeatability import norm_error
from route_probe import write_json
import json

LABELS = ['thx_fir03', 'thx_fir04', 'thx_fir05', 'thx_fir06']
PATH_NAMES = [['L->L', 'L->R'], ['R->L', 'R->R']]
BANDS = [
    (20, 100),
    (100, 300),
    (300, 1000),
    (1000, 3000),
    (3000, 8000),
    (8000, 16000),
    (16000, 22000),
]


def main():
    firs = {}
    own_heldout = {}
    offsets = {}
    for lbl in LABELS:
        m, x, y, offset = load(lbl)
        origin = m['schedule_start_output_frame']
        h, tails = identify(x, y, m['segments'], origin)
        firs[lbl] = h
        offsets[lbl] = int(offset)
        ho = {}
        for s in m['segments']:
            if s['name'].startswith('heldout'):
                start, frames = origin + s['start'], s['frames']
                pred = predict(x, h, start, frames)
                actual = y[start:start + frames]
                ho[s['name']] = norm_error(pred, actual)
        own_heldout[lbl] = {'heldout': ho, 'truncation': tails}
        print(f"=== {lbl} (offset={offset}) own-session heldout ===")
        for k, v in ho.items():
            print(f"  {k}: {v*100:.4f}%")

    print("\n=== Pairwise FIR L2 diff & per-path diff ===")
    pairwise = []
    for i, a in enumerate(LABELS):
        for b in LABELS[i + 1:]:
            ha, hb = firs[a], firs[b]
            tot = norm_error(hb, ha)
            per_path = {}
            parts = []
            for ear in range(2):
                for inp in range(2):
                    val = norm_error(hb[:, ear, inp], ha[:, ear, inp])
                    key = PATH_NAMES[inp][ear]
                    per_path[key] = val
                    parts.append(f"{key}={val*100:.4f}%")
            pairwise.append({'a': a, 'b': b, 'total': tot, 'per_path': per_path})
            print(f"  {b} vs {a}: total={tot*100:.4f}% | " + ", ".join(parts))

    print("\n=== Peak tap index & RMS per path ===")
    peak_info = {}
    for lbl in LABELS:
        h = firs[lbl]
        info = {}
        parts = []
        for ear in range(2):
            for inp in range(2):
                key = PATH_NAMES[inp][ear]
                idx = int(np.argmax(np.abs(h[:, ear, inp])))
                val = float(h[idx, ear, inp])
                rms = float(np.sqrt(np.mean(h[:, ear, inp] ** 2)))
                info[key] = {'peak_tap': idx, 'peak_val': val, 'rms': rms}
                parts.append(f"{key}:@{idx}={val:+.4f}")
        peak_info[lbl] = info
        print(f"  {lbl}: " + " | ".join(parts))

    print("\n=== Frequency-band diff ===")
    freqs = np.fft.rfftfreq(len(firs[LABELS[0]]), 1.0 / 48000.0)
    band_results = {}
    for a, b in [('thx_fir03', 'thx_fir04'), ('thx_fir03', 'thx_fir05'), ('thx_fir04', 'thx_fir05'), ('thx_fir05', 'thx_fir06')]:
        Ha = np.fft.rfft(firs[a], axis=0)
        Hb = np.fft.rfft(firs[b], axis=0)
        print(f"-- {b} vs {a} --")
        rows = []
        for f0, f1 in BANDS:
            mask = (freqs >= f0) & (freqs < f1)
            rel = float(np.linalg.norm(Hb[mask] - Ha[mask]) / np.linalg.norm(Ha[mask]))
            mag_db = float(20.0 * np.log10(np.sqrt(np.mean(np.abs(Hb[mask]) ** 2)) / np.sqrt(np.mean(np.abs(Ha[mask]) ** 2))))
            ph = np.angle(Hb[mask] * np.conj(Ha[mask]))
            mean_ph = float(np.degrees(np.mean(ph)))
            std_ph = float(np.degrees(np.std(ph)))
            # Linear-phase slope check (delay in samples)
            f_band = freqs[mask]
            # Weighted average across paths using Ha energy
            w = np.abs(Ha[mask]) ** 2
            ang_w = np.angle(np.sum(w * (Hb[mask] * np.conj(Ha[mask])) / np.maximum(np.abs(Hb[mask] * Ha[mask]), 1e-30), axis=(1, 2)))
            rows.append({'band_hz': [f0, f1], 'vec_diff': rel, 'mag_ratio_db': mag_db, 'mean_phase_deg': mean_ph, 'std_phase_deg': std_ph})
            print(f"  {f0:5d}-{f1:5d} Hz: vec_diff={rel*100:7.4f}% | mag={mag_db:+7.4f} dB | mean_ph={mean_ph:+7.3f} deg (std={std_ph:.3f})")
        band_results[f"{b}_vs_{a}"] = rows

    # Check impulse-response time localization of the difference (first 512 taps around prefix vs tail)
    print("\n=== Time-domain difference localization (relative to thx_fir03) ===")
    h0 = firs['thx_fir03']
    time_diff = {}
    for b in ['thx_fir04', 'thx_fir05', 'thx_fir06']:
        diff = firs[b] - h0
        d_energy = np.sum(diff ** 2, axis=(1, 2))
        tot_d = float(np.sum(d_energy))
        peak_d_tap = int(np.argmax(d_energy))
        slices = [
            ('0..1024', 0, 1024),
            ('1024..1152', 1024, 1152),
            ('1152..1536', 1152, 1536),
            ('1536..2048', 1536, 2048),
            ('2048..4096', 2048, 4096),
            ('4096..16384', 4096, 16384),
        ]
        dist = {name: float(np.sum(d_energy[s:e]) / max(tot_d, 1e-30)) for name, s, e in slices}
        time_diff[b] = {'peak_diff_tap': peak_d_tap, 'energy_fraction_by_tap_range': dist}
        print(f"  {b} vs thx_fir03: peak_diff_tap={peak_d_tap} | " + ", ".join(f"{k}:{v*100:.1f}%" for k, v in dist.items()))

    report = {
        'labels': LABELS,
        'offsets': offsets,
        'own_heldout': own_heldout,
        'pairwise_fir_diff': pairwise,
        'peak_info': peak_info,
        'band_diff': band_results,
        'time_localization_vs_fir03': time_diff,
    }
    write_json(ROOT / 'thx-cross-session-fir-diff.json', report)
    print("\nSaved reference/thx-cross-session-fir-diff.json")


if __name__ == '__main__':
    main()
