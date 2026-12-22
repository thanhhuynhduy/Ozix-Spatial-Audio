#pragma once

#include "ozix_dsp/biquad.hpp"
#include "ozix_dsp/config.hpp"
#include "ozix_dsp/fft_convolver.hpp"
#include "ozix_dsp/limiter.hpp"

#include <array>
#include <atomic>
#include <cstddef>
#include <string>
#include <vector>

namespace ozix {

struct EngineStats {
    uint64_t frames_processed = 0;
    uint64_t skipped_channel_blocks = 0;
    uint64_t total_channel_blocks = 0;
    bool using_neon = false;
};

// Full Ozix 8ch -> 2ch DSP engine (48 kHz):
//   source0..7 -> 16x PartitionedConvolver (skips silent channels)
//   -> live bypass (preMixL/R)
//   -> preamp + auto headroom (eqPreL/R)
//   -> 10x peaking biquad per ear (eqL/R)
//   -> output attenuation (before limiter in Classic, after limiter in Music)
//   -> linked stereo limiter (ozix_limiter.c / ozix_music_limiter.c)
//   -> final sample clamp (+/-0.95 Classic, +/-0.92 Music)
class OzixEngine {
public:
    explicit OzixEngine(ProcessingMode mode = ProcessingMode::Classic,
                        std::size_t block_size = 256,
                        int sample_rate = kSampleRate);

    bool load_ir_directory(const std::string& dir_path, std::string* error_out = nullptr);
    void set_ir_channel(int channel_index, const float* left_ear, const float* right_ear, std::size_t length);

    void update_settings(const Settings& s, bool immediate = false);
    void set_skip_silent_channels(bool enabled) noexcept { skip_silent_.store(enabled, std::memory_order_relaxed); }
    void reset();

    // Processes planar 8-channel input (any pointer may be nullptr for silent channel)
    // into stereo left/right output buffers. Zero allocations, lock-free.
    void process_planar(const std::array<const float*, kNumInputChannels>& inputs,
                        float* out_left,
                        float* out_right,
                        std::size_t num_frames);

    // Convenience for interleaved input (channels = 2 for stereo or 8 for 7.1)
    // into interleaved stereo float32 output.
    void process_interleaved(const float* input,
                             int input_channels,
                             float* output_stereo,
                             std::size_t num_frames);

    EngineStats stats() const noexcept;
    ProcessingMode mode() const noexcept { return mode_; }
    std::size_t block_size() const noexcept { return block_size_; }

private:
    void process_internal_block(const std::array<const float*, kNumInputChannels>& inputs,
                                std::size_t offset,
                                float* out_left,
                                float* out_right);

    ProcessingMode mode_;
    std::size_t block_size_;
    int sample_rate_;

    // 8 input channels x 2 ears (L=0, R=1)
    std::array<std::array<PartitionedConvolver, kNumOutputChannels>, kNumInputChannels> convolvers_;
    std::array<BiquadChain, kNumOutputChannels> eq_;
    StereoLimiter limiter_;

    Settings active_settings_{};
    std::array<float, kNumInputChannels> channel_gains_{};
    float eq_pre_gain_ = 1.0f;
    float output_gain_ = 1.0f;
    bool spatial_enabled_ = true;

    std::atomic<bool> skip_silent_{true};
    std::atomic<uint64_t> frames_processed_{0};
    std::atomic<uint64_t> skipped_channel_blocks_{0};
    std::atomic<uint64_t> total_channel_blocks_{0};

    // Preallocated scratch buffers (sized to block_size_)
    std::vector<float> ch_buf_;
    std::vector<float> conv_l_;
    std::vector<float> conv_r_;
    std::vector<float> wet_l_;
    std::vector<float> wet_r_;
    std::vector<float> dry_l_;
    std::vector<float> dry_r_;
    std::vector<float> tmp_in_[kNumInputChannels];
    std::vector<float> tmp_out_l_;
    std::vector<float> tmp_out_r_;
};

} // namespace ozix
