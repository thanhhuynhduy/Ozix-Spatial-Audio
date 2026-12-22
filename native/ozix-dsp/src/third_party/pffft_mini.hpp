#pragma once

// Minimal self-contained power-of-2 radix-2 FFT with ARM64 NEON SIMD
// complex multiply-accumulate fast path (zero external download required).
// Drop-in replaceable with full upstream pffft on Android if desired.

#include <cmath>
#include <cstddef>
#include <vector>

#if defined(OZIX_DSP_USE_NEON) && (defined(__aarch64__) || defined(__ARM_NEON))
#include <arm_neon.h>
#define OZIX_HAVE_NEON 1
#else
#define OZIX_HAVE_NEON 0
#endif

namespace ozix::fft {

inline void radix2_fft(float* re, float* im, std::size_t n, bool inverse) {
    // Bit-reversal permutation
    for (std::size_t i = 1, j = 0; i < n; ++i) {
        std::size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            std::swap(re[i], re[j]);
            std::swap(im[i], im[j]);
        }
    }
    const double sign = inverse ? 1.0 : -1.0;
    constexpr double kPi = 3.14159265358979323846;
    for (std::size_t len = 2; len <= n; len <<= 1) {
        const double ang = sign * 2.0 * kPi / static_cast<double>(len);
        const float wlen_re = static_cast<float>(std::cos(ang));
        const float wlen_im = static_cast<float>(std::sin(ang));
        const std::size_t half = len >> 1;
        for (std::size_t i = 0; i < n; i += len) {
            float w_re = 1.0f;
            float w_im = 0.0f;
            for (std::size_t j = 0; j < half; ++j) {
                const std::size_t u = i + j;
                const std::size_t v = u + half;
                const float t_re = re[v] * w_re - im[v] * w_im;
                const float t_im = re[v] * w_im + im[v] * w_re;
                re[v] = re[u] - t_re;
                im[v] = im[u] - t_im;
                re[u] += t_re;
                im[u] += t_im;
                const float next_re = w_re * wlen_re - w_im * wlen_im;
                w_im = w_re * wlen_im + w_im * wlen_re;
                w_re = next_re;
            }
        }
    }
    if (inverse) {
        const float inv_n = 1.0f / static_cast<float>(n);
        for (std::size_t i = 0; i < n; ++i) {
            re[i] *= inv_n;
            im[i] *= inv_n;
        }
    }
}

// Interleaved complex multiply-accumulate: accum += a * b
// Layout: [re0, im0, re1, im1, ...] for `num_bins` complex bins.
inline void cmac_interleaved(float* accum, const float* a, const float* b, std::size_t num_bins) {
    std::size_t i = 0;
#if OZIX_HAVE_NEON
    for (; i + 4 <= num_bins; i += 4) {
        float32x4x2_t va = vld2q_f32(a + 2 * i);
        float32x4x2_t vb = vld2q_f32(b + 2 * i);
        float32x4x2_t vc = vld2q_f32(accum + 2 * i);
        // re = vc.re + va.re*vb.re - va.im*vb.im
        // im = vc.im + va.re*vb.im + va.im*vb.re
        vc.val[0] = vmlaq_f32(vc.val[0], va.val[0], vb.val[0]);
        vc.val[0] = vmlsq_f32(vc.val[0], va.val[1], vb.val[1]);
        vc.val[1] = vmlaq_f32(vc.val[1], va.val[0], vb.val[1]);
        vc.val[1] = vmlaq_f32(vc.val[1], va.val[1], vb.val[0]);
        vst2q_f32(accum + 2 * i, vc);
    }
#endif
    for (; i < num_bins; ++i) {
        const float ar = a[2 * i], ai = a[2 * i + 1];
        const float br = b[2 * i], bi = b[2 * i + 1];
        accum[2 * i] += ar * br - ai * bi;
        accum[2 * i + 1] += ar * bi + ai * br;
    }
}

inline constexpr bool has_neon() noexcept {
    return OZIX_HAVE_NEON != 0;
}

} // namespace ozix::fft
