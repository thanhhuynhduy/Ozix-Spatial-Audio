#include "ozix_dsp/limiter.hpp"

extern "C" {
typedef void* OzixHandle;
typedef struct { int hint; float lower; float upper; } OzixRangeHint;
typedef struct OzixDescriptor OzixDescriptor;
struct OzixDescriptor {
    unsigned long id;
    const char* label;
    int properties;
    const char* name;
    const char* maker;
    const char* copyright;
    unsigned long port_count;
    const int* port_descriptors;
    const char* const* port_names;
    const OzixRangeHint* port_hints;
    void* implementation;
    OzixHandle (*instantiate)(const OzixDescriptor*, unsigned long);
    void (*connect)(OzixHandle, unsigned long, float*);
    void (*activate)(OzixHandle);
    void (*run)(OzixHandle, unsigned long);
    void (*run_adding)(OzixHandle, unsigned long);
    void (*set_adding_gain)(OzixHandle, float);
    void (*deactivate)(OzixHandle);
    void (*cleanup)(OzixHandle);
};

const OzixDescriptor* ozix_classic_ladspa_descriptor(unsigned long index);
const OzixDescriptor* ladspa_descriptor(unsigned long index);
}

namespace ozix {

static const OzixDescriptor* get_desc(ProcessingMode mode) {
    return (mode == ProcessingMode::Music)
        ? ladspa_descriptor(0)
        : ozix_classic_ladspa_descriptor(0);
}

StereoLimiter::StereoLimiter(ProcessingMode mode, int sample_rate)
    : mode_(mode), sample_rate_(sample_rate) {
    const OzixDescriptor* d = get_desc(mode_);
    if (d && d->instantiate) {
        handle_ = d->instantiate(d, static_cast<unsigned long>(sample_rate_));
    }
}

StereoLimiter::~StereoLimiter() {
    if (!handle_) return;
    get_desc(mode_)->cleanup(handle_);
    handle_ = nullptr;
}

void StereoLimiter::reset() {
    if (!handle_) return;
    get_desc(mode_)->activate(handle_);
}

void StereoLimiter::process(float* left, float* right, std::size_t num_frames) {
    if (!handle_ || num_frames == 0) return;
    const OzixDescriptor* d = get_desc(mode_);
    d->connect(handle_, 0, left);
    d->connect(handle_, 1, right);
    d->connect(handle_, 2, left);
    d->connect(handle_, 3, right);
    d->run(handle_, static_cast<unsigned long>(num_frames));
}

} // namespace ozix
