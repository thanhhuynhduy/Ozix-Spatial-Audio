#include "ozix_dsp/wav_loader.hpp"

#include <cstdint>
#include <cstring>
#include <fstream>

namespace ozix {

namespace {
uint16_t read_u16(const uint8_t* p) {
    return static_cast<uint16_t>(p[0]) | (static_cast<uint16_t>(p[1]) << 8);
}

uint32_t read_u32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) |
           (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) |
           (static_cast<uint32_t>(p[3]) << 24);
}
} // namespace

bool load_float32_wav(const std::string& path, WavData& out, std::string* error_out) {
    auto fail = [&](const std::string& msg) {
        if (error_out) *error_out = msg;
        return false;
    };

    std::ifstream file(path, std::ios::binary);
    if (!file) return fail("Cannot open WAV: " + path);

    uint8_t header[12];
    if (!file.read(reinterpret_cast<char*>(header), 12)) return fail("Truncated WAV header: " + path);
    if (std::memcmp(header, "RIFF", 4) != 0 || std::memcmp(header + 8, "WAVE", 4) != 0) {
        return fail("Not a RIFF/WAVE file: " + path);
    }

    int format = 0;
    int channels = 0;
    int rate = 0;
    int bits = 0;
    int align = 0;
    std::streampos data_pos = 0;
    uint32_t data_size = 0;
    bool has_fmt = false, has_data = false;

    uint8_t chunk[8];
    while (file.read(reinterpret_cast<char*>(chunk), 8)) {
        const uint32_t size = read_u32(chunk + 4);
        const std::streampos pos = file.tellg();
        if (std::memcmp(chunk, "fmt ", 4) == 0 && size >= 16) {
            std::vector<uint8_t> buf(size);
            if (!file.read(reinterpret_cast<char*>(buf.data()), size)) return fail("Truncated fmt chunk");
            format = read_u16(buf.data());
            channels = read_u16(buf.data() + 2);
            rate = static_cast<int>(read_u32(buf.data() + 4));
            align = read_u16(buf.data() + 12);
            bits = read_u16(buf.data() + 14);
            if (format == 65534 && size >= 26) {
                format = read_u16(buf.data() + 24);
            }
            has_fmt = true;
        } else if (std::memcmp(chunk, "data", 4) == 0) {
            data_pos = pos;
            data_size = size;
            has_data = true;
        }
        file.seekg(pos + static_cast<std::streamoff>(size + (size % 2)));
    }

    if (!has_fmt || !has_data) return fail("Missing fmt/data chunk in WAV: " + path);
    if (format != 3 || bits != 32 || channels <= 0 || align != channels * 4) {
        return fail("Expected IEEE float32 WAV: " + path);
    }
    if (data_size % static_cast<uint32_t>(align) != 0) {
        return fail("Partial audio frame in WAV: " + path);
    }

    const std::size_t frames = data_size / static_cast<uint32_t>(align);
    file.clear();
    file.seekg(data_pos);
    std::vector<float> interleaved(frames * static_cast<std::size_t>(channels));
    if (!file.read(reinterpret_cast<char*>(interleaved.data()), data_size)) {
        return fail("Failed reading WAV data: " + path);
    }

    out.sample_rate = rate;
    out.channels = channels;
    out.frames = frames;
    out.planar.assign(channels, std::vector<float>(frames));
    for (std::size_t f = 0; f < frames; ++f) {
        for (int c = 0; c < channels; ++c) {
            out.planar[c][f] = interleaved[f * channels + c];
        }
    }
    return true;
}

} // namespace ozix
