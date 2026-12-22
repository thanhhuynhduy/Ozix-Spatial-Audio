#include "ozix_dsp/config.hpp"

#include <algorithm>
#include <cmath>
#include <complex>
#include <vector>

namespace ozix {

namespace {
constexpr double kPi = 3.14159265358979323846;

double clamp_d(double v, double lo, double hi) {
    if (!std::isfinite(v)) return lo;
    return std::max(lo, std::min(hi, v));
}
} // namespace

double db_to_linear(double db) {
    return std::pow(10.0, db / 20.0);
}

Settings clamp_settings(const Settings& s) {
    Settings out = s;
    for (auto& g : out.gains_db) g = clamp_d(g, -12.0, 12.0);
    out.preamp_db = clamp_d(out.preamp_db, -24.0, 0.0);
    out.output_gain_db = clamp_d(out.output_gain_db, -12.0, 0.0);
    out.bass_boost_level = clamp_d(out.bass_boost_level, 0.0, 100.0);
    out.normalization_level = clamp_d(out.normalization_level, 0.0, 100.0);
    out.vocal_clarity_level = clamp_d(out.vocal_clarity_level, 0.0, 100.0);
    for (auto& ch : out.channel_gains_db) ch = clamp_d(ch, -12.0, 12.0);
    out.distance = clamp_d(out.distance, 0.0, 100.0);
    return out;
}

std::array<double, kNumEqBands> effective_gains_db(const Settings& raw) {
    const Settings s = clamp_settings(raw);
    std::array<double, kNumEqBands> gains{};
    if (s.enabled) gains = s.gains_db;
    if (s.bass_boost && s.bass_boost_level > 0.0) {
        const double scale = s.bass_boost_level / kThxReferenceLevel;
        for (int i = 0; i < kNumEqBands; ++i) gains[i] += kBassBoostCurve55[i] * scale;
    }
    if (s.normalization && s.normalization_level > 0.0) {
        const double scale = s.normalization_level / kThxReferenceLevel;
        for (int i = 0; i < kNumEqBands; ++i) gains[i] += kNormalizationCurve55[i] * scale;
    }
    if (s.vocal_clarity && s.vocal_clarity_level > 0.0) {
        const double scale = s.vocal_clarity_level / kThxReferenceLevel;
        for (int i = 0; i < kNumEqBands; ++i) gains[i] += kVocalClarityCurve55[i] * scale;
    }
    for (auto& g : gains) g = clamp_d(g, -20.0, 20.0);
    return gains;
}

double distance_surround_trim_db(double distance) {
    const double d = clamp_d(distance, 0.0, 100.0);
    if (d <= 53.0) {
        return (53.0 - d) / 53.0 * 2.0;
    }
    return -((d - 53.0) / 47.0 * 3.0);
}

double music_band_quality(double hz, double sample_rate) {
    const double w = 2.0 * kPi * hz / sample_rate;
    return 1.0 / (2.0 * std::sinh(std::log(2.0) * w / std::sin(w)));
}

BiquadCoeffs peaking_coeffs(double hz, double db, double q, double sample_rate) {
    if (db == 0.0) {
        return {1.0, 0.0, 0.0, 0.0, 0.0};
    }
    const double w = 2.0 * kPi * hz / sample_rate;
    const double a = std::pow(10.0, db / 40.0);
    const double alpha = std::sin(w) / (2.0 * q);
    const double a0 = 1.0 + alpha / a;
    const double cos_w = std::cos(w);
    return {
        (1.0 + alpha * a) / a0,
        (-2.0 * cos_w) / a0,
        (1.0 - alpha * a) / a0,
        (-2.0 * cos_w) / a0,
        (1.0 - alpha / a) / a0
    };
}

double composite_response_db(double hz, const std::array<double, kNumEqBands>& gains, ProcessingMode mode) {
    const double w = -2.0 * kPi * hz / static_cast<double>(kSampleRate);
    const std::complex<double> z = std::exp(std::complex<double>(0.0, w));
    const std::complex<double> z2 = z * z;
    std::complex<double> h(1.0, 0.0);
    const auto& freqs = (mode == ProcessingMode::Music) ? kMusicFrequencies : kClassicFrequencies;
    for (int i = 0; i < kNumEqBands; ++i) {
        const double q = (mode == ProcessingMode::Music) ? music_band_quality(freqs[i]) : kClassicEqQ;
        const BiquadCoeffs c = peaking_coeffs(freqs[i], gains[i], q, kSampleRate);
        const std::complex<double> num = c.b0 + c.b1 * z + c.b2 * z2;
        const std::complex<double> den = 1.0 + c.a1 * z + c.a2 * z2;
        h *= num / den;
    }
    const double mag = std::max(std::abs(h), 1e-12);
    return 20.0 * std::log10(mag);
}

double auto_headroom_compensation_db(const Settings& raw, ProcessingMode mode) {
    const Settings s = clamp_settings(raw);
    if (mode == ProcessingMode::Music) {
        // Matches MusicEQ.py: limiter handles peaks; manual preamp stays effective.
        return s.enabled ? s.preamp_db : 0.0;
    }
    const bool any_active = s.enabled || s.bass_boost || s.normalization || s.vocal_clarity;
    if (!any_active) return 0.0;
    const auto composed = effective_gains_db(s);
    const bool any_positive = std::any_of(composed.begin(), composed.end(), [](double v) { return v > 0.0; });
    double headroom = 0.0;
    if (s.auto_headroom && any_positive) {
        // Loudness-matched headroom: mean EQ response across 50 Hz - 12 kHz + 1.5 dB margin.
        // Matches teknik/UserEQ.py; linked stereo limiter handles transient peaks smoothly.
        double sum_db = 0.0;
        constexpr int kSteps = 200;
        for (int i = 0; i <= kSteps; ++i) {
            const double f = 50.0 * std::pow(240.0, static_cast<double>(i) / static_cast<double>(kSteps));
            sum_db += composite_response_db(f, composed, mode);
        }
        const double mean_db = sum_db / static_cast<double>(kSteps + 1);
        if (mean_db > 0.0) {
            headroom = std::min(4.0, std::ceil((mean_db + 1.5) * 10.0) / 10.0);
        }
    }
    const double preamp = s.enabled ? s.preamp_db : 0.0;
    return preamp - headroom;
}

std::array<double, kNumInputChannels> channel_linear_gains(const Settings& raw) {
    const Settings s = clamp_settings(raw);
    const double trim = distance_surround_trim_db(s.distance);
    std::array<double, kNumInputChannels> out{};
    for (int i = 0; i < kNumInputChannels; ++i) {
        double total_db = s.channel_gains_db[i];
        if (i == 2 && s.center_reference) {
            total_db += 4.0;
        }
        if (i >= 4 && i <= 7) {
            total_db += trim;
        }
        out[i] = db_to_linear(total_db);
    }
    return out;
}

} // namespace ozix
