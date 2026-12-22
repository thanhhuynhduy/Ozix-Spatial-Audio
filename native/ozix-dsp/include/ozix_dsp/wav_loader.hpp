#pragma once

#include <cstddef>
#include <string>
#include <vector>

namespace ozix {

struct WavData {
    int sample_rate = 0;
    int channels = 0;
    std::size_t frames = 0;
    // Planar channel buffers (size == channels)
    std::vector<std::vector<float>> planar;
};

// Loads 48 kHz IEEE float32 (format=3, including WAVE_FORMAT_EXTENSIBLE) WAV file.
bool load_float32_wav(const std::string& path, WavData& out, std::string* error_out = nullptr);

} // namespace ozix
