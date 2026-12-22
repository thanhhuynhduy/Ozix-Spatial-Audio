#pragma once

#include "ozix_dsp/config.hpp"

#include <array>

namespace ozix {

// 10-band cascaded RBJ peaking biquad EQ for one ear with smooth gain ramping.
class BiquadChain {
public:
    explicit BiquadChain(double sample_rate = kSampleRate, ProcessingMode mode = ProcessingMode::Classic);

    void reset();
    void set_mode(ProcessingMode mode);
    void set_target_gains(const std::array<double, kNumEqBands>& gains_db, bool immediate = false);

    // Processes `num_frames` samples in place. Zero allocations, lock-free.
    void process(float* data, std::size_t num_frames);

private:
    struct BandState {
        BiquadCoeffs coeffs;
        double current_db = 0.0;
        double target_db = 0.0;
        double z1 = 0.0;
        double z2 = 0.0;
    };

    void update_band_coeffs(std::size_t band);

    double sample_rate_;
    ProcessingMode mode_;
    double smoothing_step_db_;
    std::array<BandState, kNumEqBands> bands_{};
};

} // namespace ozix
