#include "ozix_dsp/fft_convolver.hpp"
#include "third_party/pffft_mini.hpp"

#include <algorithm>
#include <cstring>

namespace ozix {

PartitionedConvolver::PartitionedConvolver(std::size_t block_size)
    : block_size_(block_size),
      fft_size_(block_size * 2),
      num_bins_(block_size + 1),
      time_buf_(fft_size_ * 2, 0.0f),
      prev_input_(block_size_, 0.0f),
      accum_spec_(num_bins_ * 2, 0.0f) {}

void PartitionedConvolver::load_ir(const float* ir, std::size_t ir_length) {
    if (!ir || ir_length == 0) {
        num_partitions_ = 0;
        ir_spectra_.clear();
        fdl_.clear();
        return;
    }
    num_partitions_ = (ir_length + block_size_ - 1) / block_size_;
    const std::size_t stride = num_bins_ * 2;
    ir_spectra_.assign(num_partitions_ * stride, 0.0f);
    fdl_.assign(num_partitions_ * stride, 0.0f);
    fdl_pos_ = 0;

    std::vector<float> re(fft_size_, 0.0f);
    std::vector<float> im(fft_size_, 0.0f);
    for (std::size_t p = 0; p < num_partitions_; ++p) {
        std::fill(re.begin(), re.end(), 0.0f);
        std::fill(im.begin(), im.end(), 0.0f);
        const std::size_t start = p * block_size_;
        const std::size_t count = std::min(block_size_, ir_length - start);
        std::memcpy(re.data(), ir + start, count * sizeof(float));
        fft::radix2_fft(re.data(), im.data(), fft_size_, false);
        float* dst = ir_spectra_.data() + p * stride;
        for (std::size_t k = 0; k < num_bins_; ++k) {
            dst[2 * k] = re[k];
            dst[2 * k + 1] = im[k];
        }
    }
    reset();
}

void PartitionedConvolver::reset() {
    std::fill(fdl_.begin(), fdl_.end(), 0.0f);
    std::fill(prev_input_.begin(), prev_input_.end(), 0.0f);
    std::fill(accum_spec_.begin(), accum_spec_.end(), 0.0f);
    fdl_pos_ = 0;
}

void PartitionedConvolver::process_block(const float* input, float* output) {
    if (num_partitions_ == 0) {
        std::memset(output, 0, block_size_ * sizeof(float));
        return;
    }
    float* re = time_buf_.data();
    float* im = time_buf_.data() + fft_size_;

    // Overlap-save: [prev_input_ (block_size_)] [input (block_size_)]
    std::memcpy(re, prev_input_.data(), block_size_ * sizeof(float));
    std::memcpy(re + block_size_, input, block_size_ * sizeof(float));
    std::memcpy(prev_input_.data(), input, block_size_ * sizeof(float));
    std::memset(im, 0, fft_size_ * sizeof(float));

    fft::radix2_fft(re, im, fft_size_, false);

    const std::size_t stride = num_bins_ * 2;
    float* cur_slot = fdl_.data() + fdl_pos_ * stride;
    for (std::size_t k = 0; k < num_bins_; ++k) {
        cur_slot[2 * k] = re[k];
        cur_slot[2 * k + 1] = im[k];
    }

    std::memset(accum_spec_.data(), 0, stride * sizeof(float));
    for (std::size_t p = 0; p < num_partitions_; ++p) {
        const std::size_t slot = (fdl_pos_ + num_partitions_ - p) % num_partitions_;
        const float* x_spec = fdl_.data() + slot * stride;
        const float* h_spec = ir_spectra_.data() + p * stride;
        fft::cmac_interleaved(accum_spec_.data(), x_spec, h_spec, num_bins_);
    }

    // Reconstruct Hermitian symmetric spectrum for inverse FFT
    re[0] = accum_spec_[0];
    im[0] = 0.0f;
    re[block_size_] = accum_spec_[2 * block_size_];
    im[block_size_] = 0.0f;
    for (std::size_t k = 1; k < block_size_; ++k) {
        const float kr = accum_spec_[2 * k];
        const float ki = accum_spec_[2 * k + 1];
        re[k] = kr;
        im[k] = ki;
        re[fft_size_ - k] = kr;
        im[fft_size_ - k] = -ki;
    }

    fft::radix2_fft(re, im, fft_size_, true);
    // Keep the valid second half (overlap-save)
    std::memcpy(output, re + block_size_, block_size_ * sizeof(float));

    fdl_pos_ = (fdl_pos_ + 1) % num_partitions_;
}

} // namespace ozix
