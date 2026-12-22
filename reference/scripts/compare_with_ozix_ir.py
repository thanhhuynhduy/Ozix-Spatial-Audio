"""Compare a newly fitted 8x2 THX FIR against Ozix's existing BlackShark V3 X IRs.

Read-only diagnostic; does not modify Ozix model files.
"""
import argparse, json
from pathlib import Path
from fit_session_fir_8ch import ROOT, np, CHANNELS, CH_NAMES
from analyze_route import read_wav, lag
from route_probe import write_json

OZIX_IR_FILES = ['FL.wav', 'FR.wav', 'FC.wav', 'LFE.wav', 'BL.wav', 'BR.wav', 'SL.wav', 'SR.wav']


def load_ozix_irs():
    ir_dir = ROOT.parent / 'teknik' / 'model' / 'ir'
    h = np.zeros((16384, 2, CHANNELS))
    for ch, name in enumerate(OZIX_IR_FILES):
        data = read_wav(ir_dir / name)
        n = min(len(data), 16384)
        h[:n, :, ch] = data[:n, :2]
    return h


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('label')
    args = parser.parse_args()

    model_path = ROOT / 'models' / f'{args.label}_8x2.npz'
    z = np.load(model_path)
    h_thx = z['fir']
    h_ozix = load_ozix_irs()

    rows = []
    print(f"=== Comparing {args.label} (THX Hammerhead) vs Ozix BlackShark V3 X IRs ===")
    print(f"{'CH':>4s} | {'Ozix L/R RMS':>15s} | {'THX L/R RMS':>15s} | {'Ozix ILD':>9s} | {'THX ILD':>9s} | {'Ozix ITD':>8s} | {'THX ITD':>8s} | {'Mag diff (100-8k)':>17s}")
    freqs = np.fft.rfftfreq(len(h_thx), 1.0 / 48000.0)
    band = (freqs >= 100) & (freqs <= 8000)

    for ch in range(CHANNELS):
        o_l_rms = float(np.sqrt(np.mean(h_ozix[:, 0, ch] ** 2)))
        o_r_rms = float(np.sqrt(np.mean(h_ozix[:, 1, ch] ** 2)))
        t_l_rms = float(np.sqrt(np.mean(h_thx[:, 0, ch] ** 2)))
        t_r_rms = float(np.sqrt(np.mean(h_thx[:, 1, ch] ** 2)))

        o_ild = float(20 * np.log10(max(o_l_rms, 1e-20) / max(o_r_rms, 1e-20)))
        t_ild = float(20 * np.log10(max(t_l_rms, 1e-20) / max(t_r_rms, 1e-20)))

        o_itd = int(np.argmax(np.abs(h_ozix[:, 1, ch])) - np.argmax(np.abs(h_ozix[:, 0, ch])))
        t_itd = int(np.argmax(np.abs(h_thx[:, 1, ch])) - np.argmax(np.abs(h_thx[:, 0, ch])))

        Ho = np.abs(np.fft.rfft(h_ozix[:, :, ch], axis=0))[band]
        Ht = np.abs(np.fft.rfft(h_thx[:, :, ch], axis=0))[band]
        mag_diff_db = float(20 * np.log10(np.sqrt(np.mean(Ht ** 2)) / max(np.sqrt(np.mean(Ho ** 2)), 1e-20)))

        # Normalized stereo-to-stereo shape correlation ignoring global delay/gain
        o_spec = np.sqrt(np.sum(np.abs(np.fft.rfft(h_ozix[:, :, ch], axis=0))[band] ** 2, axis=1))
        t_spec = np.sqrt(np.sum(np.abs(np.fft.rfft(h_thx[:, :, ch], axis=0))[band] ** 2, axis=1))
        o_db = 20 * np.log10(np.maximum(o_spec, 1e-12))
        t_db = 20 * np.log10(np.maximum(t_spec, 1e-12))
        o_db -= np.mean(o_db)
        t_db -= np.mean(t_db)
        spec_rms_db = float(np.sqrt(np.mean((t_db - o_db) ** 2)))

        rows.append({
            'channel': ch,
            'name': CH_NAMES[ch],
            'ozix_rms': [o_l_rms, o_r_rms],
            'thx_rms': [t_l_rms, t_r_rms],
            'ozix_ild_db': o_ild,
            'thx_ild_db': t_ild,
            'ozix_itd_frames': o_itd,
            'thx_itd_frames': t_itd,
            'level_diff_db_100_8k': mag_diff_db,
            'mean_centered_mag_rms_diff_db': spec_rms_db,
        })
        print(
            f"{CH_NAMES[ch]:>4s} | {o_l_rms:.4f}/{o_r_rms:.4f} | {t_l_rms:.4f}/{t_r_rms:.4f} | "
            f"{o_ild:+8.2f} | {t_ild:+8.2f} | {o_itd:+8d} | {t_itd:+8d} | {mag_diff_db:+7.2f} dB (shape {spec_rms_db:.2f} dB)"
        )

    out = ROOT / f'{args.label}-vs-ozix-comparison.json'
    write_json(out, {'label': args.label, 'ozix_reference': 'teknik/model/ir/*.wav (BlackShark V3 X)', 'channels': rows})
    print(f"Saved {out}")


if __name__ == '__main__':
    main()
