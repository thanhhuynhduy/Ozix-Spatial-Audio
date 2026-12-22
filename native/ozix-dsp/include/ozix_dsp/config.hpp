#pragma once

#include <array>
#include <cstddef>
#include <string>

namespace ozix {

constexpr int kSampleRate = 48000;
constexpr int kNumInputChannels = 8;
constexpr int kNumOutputChannels = 2;
constexpr int kNumEqBands = 10;
constexpr double kThxReferenceLevel = 55.0;
constexpr double kClassicEqQ = 1.4;
constexpr float kClassicCeiling = 0.95f;
constexpr float kMusicCeiling = 0.92f;

enum class ProcessingMode {
    Classic,
    Music,
};

// Matches teknik/UserEQ.py schema: 5 defaults and ranges.
struct Settings {
    bool enabled = true;
    std::array<double, kNumEqBands> gains_db{};
    double preamp_db = 0.0;
    bool auto_headroom = true;
    bool center_reference = true;
    double output_gain_db = 0.0;
    bool spatial_enabled = true;
    bool bass_boost = false;
    double bass_boost_level = 55.0;
    bool normalization = false;
    double normalization_level = 55.0;
    bool vocal_clarity = false;
    double vocal_clarity_level = 55.0;
    std::array<double, kNumInputChannels> channel_gains_db{};
    double distance = 53.0;
};

constexpr std::array<double, kNumEqBands> kClassicFrequencies = {
    31.0, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0
};

constexpr std::array<double, kNumEqBands> kMusicFrequencies = {
    37.0, 64.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0
};

constexpr std::array<double, kNumEqBands> kBassBoostCurve55 = {
    5.03, 5.30, 3.62, -0.12, -0.20, -0.05, -0.01, 0.0, 0.0, 0.0
};

constexpr std::array<double, kNumEqBands> kNormalizationCurve55 = {
    4.16, 3.17, 2.41, 2.70, 2.76, 1.66, 1.17, 0.90, 1.74, 4.07
};

constexpr std::array<double, kNumEqBands> kVocalClarityCurve55 = {
    -0.03, -0.03, -0.16, -0.61, -2.03, 5.33, 7.52, 5.35, -1.88, -0.40
};

constexpr std::array<double, kNumEqBands> kMusicPresetGains = {
    6.6, 8.4, 6.7, 3.2, 1.8, 3.0, 4.9, 6.3, 5.8, 2.3
};

// Matches channel-contract-thx-hammerhead.json (FL, FR, FC, LFE, RL->BL, RR->BR, SL, SR)
constexpr std::array<const char*, kNumInputChannels> kIrFilenames = {
    "FL.wav", "FR.wav", "FC.wav", "LFE.wav", "BL.wav", "BR.wav", "SL.wav", "SR.wav"
};

struct BiquadCoeffs {
    double b0 = 1.0;
    double b1 = 0.0;
    double b2 = 0.0;
    double a1 = 0.0;
    double a2 = 0.0;
};

Settings clamp_settings(const Settings& s);
std::array<double, kNumEqBands> effective_gains_db(const Settings& s);
double distance_surround_trim_db(double distance);
double music_band_quality(double hz, double sample_rate = kSampleRate);
BiquadCoeffs peaking_coeffs(double hz, double db, double q = kClassicEqQ, double sample_rate = kSampleRate);
double composite_response_db(double hz, const std::array<double, kNumEqBands>& gains, ProcessingMode mode = ProcessingMode::Classic);
double auto_headroom_compensation_db(const Settings& s, ProcessingMode mode = ProcessingMode::Classic);
std::array<double, kNumInputChannels> channel_linear_gains(const Settings& s);
double db_to_linear(double db);

} // namespace ozix
