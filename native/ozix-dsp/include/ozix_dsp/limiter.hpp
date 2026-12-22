#pragma once

#include "ozix_dsp/config.hpp"

#include <cstddef>

namespace ozix {

// Zero-allocation C++ wrapper over teknik/source/ozix_limiter.c (Classic)
// and teknik/source/ozix_music_limiter.c (Music).
class StereoLimiter {
public:
    explicit StereoLimiter(ProcessingMode mode = ProcessingMode::Classic, int sample_rate = kSampleRate);
    ~StereoLimiter();

    StereoLimiter(const StereoLimiter&) = delete;
    StereoLimiter& operator=(const StereoLimiter&) = delete;

    void reset();
    void process(float* left, float* right, std::size_t num_frames);

    ProcessingMode mode() const noexcept { return mode_; }
    float ceiling() const noexcept { return mode_ == ProcessingMode::Music ? kMusicCeiling : kClassicCeiling; }
    bool is_valid() const noexcept { return handle_ != nullptr; }

private:
    ProcessingMode mode_;
    int sample_rate_;
    void* handle_ = nullptr;
};

} // namespace ozix
