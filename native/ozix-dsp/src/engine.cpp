#include "ozix_dsp/engine.hpp"
#include "ozix_dsp/wav_loader.hpp"
#include "third_party/pffft_mini.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace ozix {

namespace {
bool is_buffer_silent(const float* data, std::size_t n) {
    if (!data) return true;
    constexpr float kEps = 1e-8f;
    for (std::size_t i = 0; i < n; ++i) {
        if (std::fabs(data[i]) > kEps) return false;
    }
    return true;
}
} // namespace

OzixEngine::OzixEngine(ProcessingMode mode, std::size_t block_size, int sample_rate)
    : mode_(mode),
      block_size_(block_size),
      sample_rate_(sample_rate),
      convolvers_{{
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
          {PartitionedConvolver(block_size), PartitionedConvolver(block_size)},
      }},
      eq_{BiquadChain(sample_rate, mode), BiquadChain(sample_rate, mode)},
      limiter_(mode, sample_rate),
      ch_buf_(block_size, 0.0f),
      conv_l_(block_size, 0.0f),
      conv_r_(block_size, 0.0f),
      wet_l_(block_size, 0.0f),
      wet_r_(block_size, 0.0f),
      dry_l_(block_size, 0.0f),
      dry_r_(block_size, 0.0f),
      tmp_out_l_(block_size, 0.0f),
      tmp_out_r_(block_size, 0.0f) {
    for (auto& buf : tmp_in_) buf.assign(block_size, 0.0f);
    update_settings(Settings{}, true);
}

bool OzixEngine::load_ir_directory(const std::string& dir_path, std::string* error_out) {
    for (int ch = 0; ch < kNumInputChannels; ++ch) {
        WavData wav;
        const std::string path = dir_path + "/" + kIrFilenames[ch];
        if (!load_float32_wav(path, wav, error_out)) {
            return false;
        }
        if (wav.sample_rate != sample_rate_ || wav.channels != 2) {
            if (error_out) *error_out = "IR must be 48 kHz stereo float32 WAV: " + path;
            return false;
        }
        set_ir_channel(ch, wav.planar[0].data(), wav.planar[1].data(), wav.frames);
    }
    return true;
}

void OzixEngine::set_ir_channel(int channel_index, const float* left_ear, const float* right_ear, std::size_t length) {
    if (channel_index < 0 || channel_index >= kNumInputChannels) return;
    convolvers_[channel_index][0].load_ir(left_ear, length);
    convolvers_[channel_index][1].load_ir(right_ear, length);
}

void OzixEngine::update_settings(const Settings& raw, bool immediate) {
    active_settings_ = clamp_settings(raw);
    const auto lin_ch = channel_linear_gains(active_settings_);
    for (int i = 0; i < kNumInputChannels; ++i) {
        channel_gains_[i] = static_cast<float>(lin_ch[i]);
    }
    const auto composed = effective_gains_db(active_settings_);
    eq_[0].set_mode(mode_);
    eq_[1].set_mode(mode_);
    eq_[0].set_target_gains(composed, immediate);
    eq_[1].set_target_gains(composed, immediate);

    eq_pre_gain_ = static_cast<float>(db_to_linear(auto_headroom_compensation_db(active_settings_, mode_)));
    output_gain_ = static_cast<float>(db_to_linear(active_settings_.output_gain_db));
    spatial_enabled_ = active_settings_.spatial_enabled;
}

void OzixEngine::reset() {
    for (auto& pair : convolvers_) {
        pair[0].reset();
        pair[1].reset();
    }
    eq_[0].reset();
    eq_[1].reset();
    limiter_.reset();
}

void OzixEngine::process_internal_block(const std::array<const float*, kNumInputChannels>& inputs,
                                        std::size_t offset,
                                        float* out_left,
                                        float* out_right) {
    std::memset(wet_l_.data(), 0, block_size_ * sizeof(float));
    std::memset(wet_r_.data(), 0, block_size_ * sizeof(float));
    std::memset(dry_l_.data(), 0, block_size_ * sizeof(float));
    std::memset(dry_r_.data(), 0, block_size_ * sizeof(float));

    const bool do_skip = skip_silent_.load(std::memory_order_relaxed);
    uint64_t skipped = 0;

    for (int ch = 0; ch < kNumInputChannels; ++ch) {
        const float* src = inputs[ch] ? (inputs[ch] + offset) : nullptr;
        const float gain = channel_gains_[ch];
        const bool silent = !src || (do_skip && is_buffer_silent(src, block_size_));

        if (!silent) {
            for (std::size_t i = 0; i < block_size_; ++i) {
                ch_buf_[i] = src[i] * gain;
            }
            if (ch == 0) std::memcpy(dry_l_.data(), ch_buf_.data(), block_size_ * sizeof(float));
            if (ch == 1) std::memcpy(dry_r_.data(), ch_buf_.data(), block_size_ * sizeof(float));
        }

        if (spatial_enabled_) {
            if (silent) {
                // Phase 4 optimization: skip FFT convolution when channel is silent.
                // (For stereo input, skips 6/8 channels = 75% CPU savings.)
                ++skipped;
                continue;
            }
            convolvers_[ch][0].process_block(ch_buf_.data(), conv_l_.data());
            convolvers_[ch][1].process_block(ch_buf_.data(), conv_r_.data());
            for (std::size_t i = 0; i < block_size_; ++i) {
                wet_l_[i] += conv_l_[i];
                wet_r_[i] += conv_r_[i];
            }
        }
    }

    if (skipped) skipped_channel_blocks_.fetch_add(skipped, std::memory_order_relaxed);
    total_channel_blocks_.fetch_add(kNumInputChannels, std::memory_order_relaxed);

    // Live bypass cross-route (preMixL/R): clean stereo FL/FR with zero cross-ear leakage.
    const float* mix_l = spatial_enabled_ ? wet_l_.data() : dry_l_.data();
    const float* mix_r = spatial_enabled_ ? wet_r_.data() : dry_r_.data();

    for (std::size_t i = 0; i < block_size_; ++i) {
        out_left[i] = mix_l[i] * eq_pre_gain_;
        out_right[i] = mix_r[i] * eq_pre_gain_;
    }

    eq_[0].process(out_left, block_size_);
    eq_[1].process(out_right, block_size_);

    if (mode_ == ProcessingMode::Classic) {
        for (std::size_t i = 0; i < block_size_; ++i) {
            out_left[i] *= output_gain_;
            out_right[i] *= output_gain_;
        }
    }

    limiter_.process(out_left, out_right, block_size_);

    const float ceiling = limiter_.ceiling();
    for (std::size_t i = 0; i < block_size_; ++i) {
        float l = out_left[i];
        float r = out_right[i];
        if (mode_ == ProcessingMode::Music) {
            l *= output_gain_;
            r *= output_gain_;
        }
        if (!std::isfinite(l)) l = 0.0f;
        if (!std::isfinite(r)) r = 0.0f;
        out_left[i] = std::max(-ceiling, std::min(ceiling, l));
        out_right[i] = std::max(-ceiling, std::min(ceiling, r));
    }
    frames_processed_.fetch_add(block_size_, std::memory_order_relaxed);
}

void OzixEngine::process_planar(const std::array<const float*, kNumInputChannels>& inputs,
                                float* out_left,
                                float* out_right,
                                std::size_t num_frames) {
    std::size_t pos = 0;
    while (pos + block_size_ <= num_frames) {
        process_internal_block(inputs, pos, out_left + pos, out_right + pos);
        pos += block_size_;
    }
    if (pos < num_frames) {
        const std::size_t rem = num_frames - pos;
        std::array<const float*, kNumInputChannels> padded{};
        for (int ch = 0; ch < kNumInputChannels; ++ch) {
            if (inputs[ch]) {
                std::memcpy(tmp_in_[ch].data(), inputs[ch] + pos, rem * sizeof(float));
                std::memset(tmp_in_[ch].data() + rem, 0, (block_size_ - rem) * sizeof(float));
                padded[ch] = tmp_in_[ch].data();
            } else {
                padded[ch] = nullptr;
            }
        }
        process_internal_block(padded, 0, tmp_out_l_.data(), tmp_out_r_.data());
        std::memcpy(out_left + pos, tmp_out_l_.data(), rem * sizeof(float));
        std::memcpy(out_right + pos, tmp_out_r_.data(), rem * sizeof(float));
    }
}

void OzixEngine::process_interleaved(const float* input,
                                     int input_channels,
                                     float* output_stereo,
                                     std::size_t num_frames) {
    const int ch_count = std::min(input_channels, kNumInputChannels);
    std::size_t pos = 0;
    while (pos < num_frames) {
        const std::size_t chunk = std::min(block_size_, num_frames - pos);
        std::array<const float*, kNumInputChannels> ptrs{};
        for (int ch = 0; ch < ch_count; ++ch) {
            for (std::size_t i = 0; i < chunk; ++i) {
                tmp_in_[ch][i] = input[(pos + i) * input_channels + ch];
            }
            if (chunk < block_size_) {
                std::memset(tmp_in_[ch].data() + chunk, 0, (block_size_ - chunk) * sizeof(float));
            }
            ptrs[ch] = tmp_in_[ch].data();
        }
        process_internal_block(ptrs, 0, tmp_out_l_.data(), tmp_out_r_.data());
        for (std::size_t i = 0; i < chunk; ++i) {
            output_stereo[(pos + i) * 2] = tmp_out_l_[i];
            output_stereo[(pos + i) * 2 + 1] = tmp_out_r_[i];
        }
        pos += chunk;
    }
}

EngineStats OzixEngine::stats() const noexcept {
    EngineStats s;
    s.frames_processed = frames_processed_.load(std::memory_order_relaxed);
    s.skipped_channel_blocks = skipped_channel_blocks_.load(std::memory_order_relaxed);
    s.total_channel_blocks = total_channel_blocks_.load(std::memory_order_relaxed);
    s.using_neon = fft::has_neon();
    return s;
}

} // namespace ozix
