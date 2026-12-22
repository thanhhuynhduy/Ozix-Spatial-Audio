#pragma once

#include <cstddef>
#include <vector>

namespace ozix {

// Partitioned uniform overlap-save FFT convolver (single input -> single output).
// Uses block_size (power of 2, e.g. 256 or 512) so FFT size = 2 * block_size.
// Supports optional ARM64 NEON SIMD complex multiply-accumulate via OZIX_DSP_USE_NEON.
class PartitionedConvolver {
public:
    explicit PartitionedConvolver(std::size_t block_size = 256);

    void load_ir(const float* ir, std::size_t ir_length);
    void reset();

    // Processes exactly `block_size_` input samples and writes `block_size_` output samples.
    // Returns false and leaves output zeroed if IR is empty.
    void process_block(const float* input, float* output);

    std::size_t block_size() const noexcept { return block_size_; }
    std::size_t num_partitions() const noexcept { return num_partitions_; }
    bool is_ready() const noexcept { return num_partitions_ > 0; }

private:
    std::size_t block_size_;
    std::size_t fft_size_;
    std::size_t num_bins_;
    std::size_t num_partitions_ = 0;
    std::size_t fdl_pos_ = 0;

    // Partitioned IR spectra: [partition][bin] interleaved real/imag (2 * num_bins_ floats)
    std::vector<float> ir_spectra_;
    // Frequency-domain delay line of input spectra: [slot][bin]
    std::vector<float> fdl_;
    // Scratch buffers (preallocated in load_ir/ctor; zero alloc in process_block)
    std::vector<float> time_buf_;
    std::vector<float> prev_input_;
    std::vector<float> accum_spec_;
};

} // namespace ozix
