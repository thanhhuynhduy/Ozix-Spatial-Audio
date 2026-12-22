#pragma once

#include "ozix_dsp/engine.hpp"

#include <atomic>
#include <cstddef>
#include <memory>
#include <vector>

#include <oboe/Oboe.h>

namespace ozix::android {

// Lock-free SPSC float ring buffer for feeding stereo PCM from AudioPlaybackCapture
// (or any producer thread) into the real-time Oboe output callback.
class SpscRingBuffer {
public:
    explicit SpscRingBuffer(std::size_t capacity_floats)
        : buffer_(capacity_floats, 0.0f), capacity_(capacity_floats) {}

    std::size_t write(const float* data, std::size_t count) noexcept;
    std::size_t read(float* out, std::size_t count) noexcept;
    void clear() noexcept;

private:
    std::vector<float> buffer_;
    std::size_t capacity_;
    std::atomic<std::size_t> write_pos_{0};
    std::atomic<std::size_t> read_pos_{0};
};

// Real-time Oboe output stream driving OzixEngine (48 kHz, LowLatency, Shared).
class OboeEngine : public oboe::AudioStreamDataCallback,
                   public oboe::AudioStreamErrorCallback {
public:
    explicit OboeEngine(std::shared_ptr<OzixEngine> dsp);
    ~OboeEngine() override;

    bool start();
    void stop();
    bool is_running() const noexcept { return running_.load(std::memory_order_acquire); }

    void push_stereo_pcm(const float* interleaved_stereo, std::size_t num_frames) noexcept;
    void set_auto_bypass(bool bypass) noexcept { auto_bypass_.store(bypass, std::memory_order_relaxed); }

    oboe::DataCallbackResult onAudioReady(oboe::AudioStream* stream,
                                          void* audio_data,
                                          int32_t num_frames) override;
    void onErrorAfterClose(oboe::AudioStream* stream, oboe::Result error) override;

private:
    std::shared_ptr<OzixEngine> dsp_;
    std::shared_ptr<oboe::AudioStream> stream_;
    SpscRingBuffer ring_;
    std::vector<float> temp_in_;
    std::atomic<bool> running_{false};
    std::atomic<bool> auto_bypass_{false};
};

} // namespace ozix::android
