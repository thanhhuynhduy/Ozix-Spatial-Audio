#include "ozix_dsp/biquad.hpp"
#include "ozix_dsp/config.hpp"
#include "ozix_dsp/engine.hpp"
#include "ozix_dsp/fft_convolver.hpp"
#include "ozix_dsp/limiter.hpp"

#include <cassert>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <limits>
#include <random>
#include <string>
#include <vector>

using namespace ozix;

namespace {

constexpr double kPi = 3.14159265358979323846;

bool approx(double a, double b, double eps = 1e-4) {
    return std::abs(a - b) <= eps;
}

void test_config_math() {
    Settings s;
    s.gains_db = kMusicPresetGains;
    s.bass_boost = true;
    s.bass_boost_level = 55.0;
    s.normalization = true;
    s.normalization_level = 55.0;
    s.vocal_clarity = true;
    s.vocal_clarity_level = 55.0;
    s.center_reference = true;
    s.distance = 53.0;

    auto eff = effective_gains_db(s);
    assert(eff[0] > 15.0 && eff[1] > 16.0);
    assert(approx(distance_surround_trim_db(53.0), 0.0, 1e-6));
    assert(approx(distance_surround_trim_db(0.0), 2.0, 1e-6));
    assert(approx(distance_surround_trim_db(100.0), -3.0, 1e-6));

    double comp_classic = auto_headroom_compensation_db(s, ProcessingMode::Classic);
    double comp_music = auto_headroom_compensation_db(s, ProcessingMode::Music);
    assert(comp_classic < -10.0 && comp_classic > -16.0);
    assert(approx(comp_music, 0.0, 1e-6));

    auto ch = channel_linear_gains(s);
    assert(approx(ch[0], 1.0, 1e-6));
    assert(approx(ch[2], std::pow(10.0, 4.0 / 20.0), 1e-6));

    std::cout << "[PASS] test_config_math (classic_headroom=" << comp_classic << " dB)\n";
}

void test_convolver_impulse_and_direct_match() {
    constexpr std::size_t kBlock = 256;
    constexpr std::size_t kIrLen = 1024;
    std::mt19937 rng(42);
    std::uniform_real_distribution<float> dist(-0.5f, 0.5f);

    std::vector<float> ir(kIrLen);
    for (auto& v : ir) v = dist(rng);

    std::vector<float> input(kBlock * 8, 0.0f);
    input[0] = 1.0f; // unit impulse
    for (std::size_t i = 500; i < input.size(); ++i) input[i] = dist(rng) * 0.25f;

    PartitionedConvolver conv(kBlock);
    conv.load_ir(ir.data(), ir.size());

    std::vector<float> got(input.size(), 0.0f);
    for (std::size_t pos = 0; pos < input.size(); pos += kBlock) {
        conv.process_block(input.data() + pos, got.data() + pos);
    }

    // Reference direct time-domain convolution
    double max_err = 0.0;
    for (std::size_t n = 0; n < input.size(); ++n) {
        double ref = 0.0;
        for (std::size_t k = 0; k < kIrLen && k <= n; ++k) {
            ref += static_cast<double>(input[n - k]) * static_cast<double>(ir[k]);
        }
        max_err = std::max(max_err, std::abs(ref - static_cast<double>(got[n])));
    }
    assert(max_err < 1e-4);
    std::cout << "[PASS] test_convolver_impulse_and_direct_match (max_err=" << max_err << ")\n";
}

void test_biquad_sine_response() {
    BiquadChain eq(kSampleRate, ProcessingMode::Classic);
    std::array<double, kNumEqBands> gains{};
    gains[5] = 6.0; // 1000 Hz +6 dB
    eq.set_target_gains(gains, true);

    constexpr std::size_t kN = 4800; // 100 ms @ 48 kHz
    std::vector<float> buf(kN);
    for (std::size_t i = 0; i < kN; ++i) {
        buf[i] = 0.1f * static_cast<float>(std::sin(2.0 * kPi * 1000.0 * i / kSampleRate));
    }
    eq.process(buf.data(), kN);

    double sum_sq = 0.0;
    for (std::size_t i = kN / 2; i < kN; ++i) sum_sq += buf[i] * buf[i];
    double rms_out = std::sqrt(sum_sq / (kN / 2));
    double rms_in = 0.1 / std::sqrt(2.0);
    double gain_db = 20.0 * std::log10(rms_out / rms_in);
    assert(std::abs(gain_db - 6.0) < 0.25);
    std::cout << "[PASS] test_biquad_sine_response (1kHz measured=" << gain_db << " dB, expected ~6.0 dB)\n";
}

void test_limiter_ceiling_and_nan() {
    for (auto mode : {ProcessingMode::Classic, ProcessingMode::Music}) {
        StereoLimiter lim(mode, kSampleRate);
        assert(lim.is_valid());
        std::vector<float> l(1024, 5.0f), r(1024, -5.0f);
        l[10] = std::numeric_limits<float>::quiet_NaN();
        r[11] = std::numeric_limits<float>::infinity();
        lim.process(l.data(), r.data(), l.size());

        float peak = 0.0f;
        for (std::size_t i = 0; i < l.size(); ++i) {
            assert(std::isfinite(l[i]) && std::isfinite(r[i]));
            peak = std::max(peak, std::max(std::abs(l[i]), std::abs(r[i])));
        }
        assert(peak <= lim.ceiling() + 1e-5f);
        std::cout << "[PASS] test_limiter_ceiling_and_nan (mode="
                  << (mode == ProcessingMode::Music ? "music" : "classic")
                  << ", peak=" << peak << ", ceiling=" << lim.ceiling() << ")\n";
    }
}

void test_engine_real_ir_and_skip_silent() {
    const std::string ir_dir = std::string(OZIX_REPO_ROOT) + "/teknik/model/ir_thx_hammerhead";
    OzixEngine engine(ProcessingMode::Classic, 256, kSampleRate);
    std::string err;
    assert(engine.load_ir_directory(ir_dir, &err) && "Failed to load real THX Hammerhead IRs");

    Settings s;
    s.spatial_enabled = true;
    s.enabled = true;
    s.gains_db = kMusicPresetGains;
    engine.update_settings(s, true);

    // Stereo input (FL/FR active, 6 other channels silent) -> expect 75% skipped channel blocks
    constexpr std::size_t kFrames = 256 * 16;
    std::vector<float> fl(kFrames), fr(kFrames), out_l(kFrames), out_r(kFrames);
    std::mt19937 rng(7);
    std::uniform_real_distribution<float> dist(-0.2f, 0.2f);
    for (std::size_t i = 0; i < kFrames; ++i) {
        fl[i] = dist(rng);
        fr[i] = dist(rng);
    }

    std::array<const float*, kNumInputChannels> in{};
    in[0] = fl.data();
    in[1] = fr.data();
    engine.process_planar(in, out_l.data(), out_r.data(), kFrames);

    EngineStats st = engine.stats();
    double skip_ratio = static_cast<double>(st.skipped_channel_blocks) / static_cast<double>(st.total_channel_blocks);
    assert(approx(skip_ratio, 0.75, 1e-6));

    double energy = 0.0;
    for (std::size_t i = 0; i < kFrames; ++i) {
        assert(std::isfinite(out_l[i]) && std::isfinite(out_r[i]));
        assert(std::abs(out_l[i]) <= kClassicCeiling + 1e-5f);
        assert(std::abs(out_r[i]) <= kClassicCeiling + 1e-5f);
        energy += out_l[i] * out_l[i] + out_r[i] * out_r[i];
    }
    assert(energy > 0.01);

    // Stereo bypass: left-only input must produce zero right-ear leakage
    s.spatial_enabled = false;
    s.enabled = false;
    engine.reset();
    engine.update_settings(s, true);
    std::vector<float> zero_r(kFrames, 0.0f);
    in[1] = zero_r.data();
    engine.process_planar(in, out_l.data(), out_r.data(), kFrames);
    float right_leak = 0.0f;
    for (float v : out_r) right_leak = std::max(right_leak, std::abs(v));
    assert(right_leak == 0.0f);

    std::cout << "[PASS] test_engine_real_ir_and_skip_silent (skip_ratio=" << skip_ratio
              << ", right_leak=" << right_leak << ", neon=" << st.using_neon << ")\n";
}

} // namespace

int main() {
    test_config_math();
    test_convolver_impulse_and_direct_match();
    test_biquad_sine_response();
    test_limiter_ceiling_and_nan();
    test_engine_real_ir_and_skip_silent();
    std::cout << "ALL OZIX-DSP TESTS PASSED!\n";
    return 0;
}
