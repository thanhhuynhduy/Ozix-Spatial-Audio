#include "ozix_dsp/biquad.hpp"

#include <cmath>

namespace ozix {

BiquadChain::BiquadChain(double sample_rate, ProcessingMode mode)
    : sample_rate_(sample_rate),
      mode_(mode),
      // Smooth gain changes over ~10 ms (480 frames @ 48 kHz) to prevent zipper noise.
      smoothing_step_db_(12.0 / (0.010 * sample_rate)) {
    for (std::size_t i = 0; i < kNumEqBands; ++i) {
        update_band_coeffs(i);
    }
}

void BiquadChain::reset() {
    for (auto& b : bands_) {
        b.z1 = 0.0;
        b.z2 = 0.0;
    }
}

void BiquadChain::set_mode(ProcessingMode mode) {
    if (mode_ == mode) return;
    mode_ = mode;
    for (std::size_t i = 0; i < kNumEqBands; ++i) {
        update_band_coeffs(i);
    }
}

void BiquadChain::set_target_gains(const std::array<double, kNumEqBands>& gains_db, bool immediate) {
    for (std::size_t i = 0; i < kNumEqBands; ++i) {
        bands_[i].target_db = gains_db[i];
        if (immediate) {
            bands_[i].current_db = gains_db[i];
            update_band_coeffs(i);
        }
    }
}

void BiquadChain::update_band_coeffs(std::size_t band) {
    const auto& freqs = (mode_ == ProcessingMode::Music) ? kMusicFrequencies : kClassicFrequencies;
    const double q = (mode_ == ProcessingMode::Music)
        ? music_band_quality(freqs[band], sample_rate_)
        : kClassicEqQ;
    bands_[band].coeffs = peaking_coeffs(freqs[band], bands_[band].current_db, q, sample_rate_);
}

void BiquadChain::process(float* data, std::size_t num_frames) {
    for (std::size_t n = 0; n < num_frames; ++n) {
        double x = static_cast<double>(data[n]);
        for (std::size_t i = 0; i < kNumEqBands; ++i) {
            auto& b = bands_[i];
            if (b.current_db != b.target_db) {
                const double diff = b.target_db - b.current_db;
                if (std::abs(diff) <= smoothing_step_db_) {
                    b.current_db = b.target_db;
                } else {
                    b.current_db += (diff > 0.0 ? smoothing_step_db_ : -smoothing_step_db_);
                }
                update_band_coeffs(i);
            }
            const BiquadCoeffs& c = b.coeffs;
            if (b.current_db == 0.0) {
                continue;
            }
            // Transposed Direct Form II
            const double y = c.b0 * x + b.z1;
            b.z1 = c.b1 * x - c.a1 * y + b.z2;
            b.z2 = c.b2 * x - c.a2 * y;
            x = y;
        }
        data[n] = static_cast<float>(x);
    }
}

} // namespace ozix
