#include "oboe_engine.hpp"

#include <algorithm>
#include <cstring>

namespace ozix::android {

std::size_t SpscRingBuffer::write(const float* data, std::size_t count) noexcept {
    const std::size_t w = write_pos_.load(std::memory_order_relaxed);
    const std::size_t r = read_pos_.load(std::memory_order_acquire);
    const std::size_t free_space = (r + capacity_ - w - 1) % capacity_;
    const std::size_t to_write = std::min(count, free_space);
    for (std::size_t i = 0; i < to_write; ++i) {
        buffer_[(w + i) % capacity_] = data[i];
    }
    write_pos_.store((w + to_write) % capacity_, std::memory_order_release);
    return to_write;
}

std::size_t SpscRingBuffer::read(float* out, std::size_t count) noexcept {
    const std::size_t r = read_pos_.load(std::memory_order_relaxed);
    const std::size_t w = write_pos_.load(std::memory_order_acquire);
    const std::size_t available = (w + capacity_ - r) % capacity_;
    const std::size_t to_read = std::min(count, available);
    for (std::size_t i = 0; i < to_read; ++i) {
        out[i] = buffer_[(r + i) % capacity_];
    }
    read_pos_.store((r + to_read) % capacity_, std::memory_order_release);
    return to_read;
}

void SpscRingBuffer::clear() noexcept {
    read_pos_.store(0, std::memory_order_relaxed);
    write_pos_.store(0, std::memory_order_release);
}

OboeEngine::OboeEngine(std::shared_ptr<OzixEngine> dsp)
    : dsp_(std::move(dsp)),
      // ~170 ms stereo ring buffer at 48 kHz
      ring_(48000 * 2 / 6),
      temp_in_(4096 * 2, 0.0f) {}

OboeEngine::~OboeEngine() {
    stop();
}

bool OboeEngine::start() {
    if (running_.load(std::memory_order_acquire)) return true;

    oboe::AudioStreamBuilder builder;
    builder.setDirection(oboe::Direction::Output)
        ->setPerformanceMode(oboe::PerformanceMode::LowLatency)
        ->setSharingMode(oboe::SharingMode::Shared)
        ->setFormat(oboe::AudioFormat::Float)
        ->setChannelCount(oboe::ChannelCount::Stereo)
        ->setSampleRate(kSampleRate)
        ->setDataCallback(this)
        ->setErrorCallback(this);

    oboe::Result result = builder.openStream(stream_);
    if (result != oboe::Result::OK || !stream_) {
        return false;
    }
    result = stream_->requestStart();
    if (result != oboe::Result::OK) {
        stream_->close();
        stream_.reset();
        return false;
    }
    running_.store(true, std::memory_order_release);
    return true;
}

void OboeEngine::stop() {
    running_.store(false, std::memory_order_release);
    if (stream_) {
        stream_->stop();
        stream_->close();
        stream_.reset();
    }
    ring_.clear();
}

void OboeEngine::push_stereo_pcm(const float* interleaved_stereo, std::size_t num_frames) noexcept {
    if (!interleaved_stereo || num_frames == 0) return;
    ring_.write(interleaved_stereo, num_frames * 2);
}

oboe::DataCallbackResult OboeEngine::onAudioReady(oboe::AudioStream* /*stream*/,
                                                  void* audio_data,
                                                  int32_t num_frames) {
    float* out = static_cast<float*>(audio_data);
    const std::size_t frames = static_cast<std::size_t>(std::max(0, num_frames));
    const std::size_t samples = frames * 2;
    if (samples > temp_in_.size()) {
        std::memset(out, 0, samples * sizeof(float));
        return oboe::DataCallbackResult::Continue;
    }

    const std::size_t got = ring_.read(temp_in_.data(), samples);
    if (got < samples) {
        std::memset(temp_in_.data() + got, 0, (samples - got) * sizeof(float));
    }

    if (auto_bypass_.load(std::memory_order_relaxed) || !dsp_) {
        std::memcpy(out, temp_in_.data(), samples * sizeof(float));
    } else {
        dsp_->process_interleaved(temp_in_.data(), 2, out, frames);
    }
    return oboe::DataCallbackResult::Continue;
}

void OboeEngine::onErrorAfterClose(oboe::AudioStream* /*stream*/, oboe::Result error) {
    // Handles route changes (e.g., USB DAC unplugged / Bluetooth switched) automatically.
    running_.store(false, std::memory_order_release);
    if (error == oboe::Result::ErrorDisconnected) {
        start();
    }
}

} // namespace ozix::android
