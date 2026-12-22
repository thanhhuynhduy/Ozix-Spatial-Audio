#include "oboe_engine.hpp"
#include "ozix_dsp/config.hpp"
#include "ozix_dsp/engine.hpp"

#include <jni.h>
#include <atomic>
#include <memory>
#include <mutex>
#include <string>

namespace {
std::mutex g_mutex;
std::shared_ptr<ozix::OzixEngine> g_dsp;
std::unique_ptr<ozix::android::OboeEngine> g_oboe;
ozix::ProcessingMode g_mode = ozix::ProcessingMode::Classic;
std::string g_ir_dir;
ozix::Settings g_last_settings;
bool g_has_settings = false;
std::atomic<bool> g_auto_bypass{false};
std::atomic<bool> g_skip_silent{true};
} // namespace

extern "C" {

JNIEXPORT jboolean JNICALL
Java_com_ozix_spatial_dsp_OzixNative_init(JNIEnv* env, jobject /*thiz*/, jstring ir_dir, jint mode_int) {
    std::lock_guard<std::mutex> lock(g_mutex);
    const char* path_c = env->GetStringUTFChars(ir_dir, nullptr);
    g_ir_dir = path_c ? path_c : "";
    env->ReleaseStringUTFChars(ir_dir, path_c);

    g_mode = (mode_int == 1) ? ozix::ProcessingMode::Music : ozix::ProcessingMode::Classic;
    auto next_dsp = std::make_shared<ozix::OzixEngine>(g_mode, 256, ozix::kSampleRate);
    std::string err;
    if (!next_dsp->load_ir_directory(g_ir_dir, &err)) {
        return JNI_FALSE;
    }
    next_dsp->set_skip_silent_channels(g_skip_silent.load(std::memory_order_relaxed));
    if (g_has_settings) {
        next_dsp->update_settings(g_last_settings, true);
    }
    g_dsp = next_dsp;
    g_oboe = std::make_unique<ozix::android::OboeEngine>(g_dsp);
    g_oboe->set_auto_bypass(g_auto_bypass.load(std::memory_order_relaxed));
    return JNI_TRUE;
}

JNIEXPORT jboolean JNICALL
Java_com_ozix_spatial_dsp_OzixNative_setProcessingMode(JNIEnv* /*env*/, jobject /*thiz*/, jint mode_int) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_ir_dir.empty()) return JNI_FALSE;
    const auto next_mode = (mode_int == 1) ? ozix::ProcessingMode::Music : ozix::ProcessingMode::Classic;
    if (next_mode == g_mode && g_dsp) return JNI_TRUE;

    const bool was_running = (g_oboe && g_oboe->is_running());
    if (g_oboe) g_oboe->stop();

    auto next_dsp = std::make_shared<ozix::OzixEngine>(next_mode, 256, ozix::kSampleRate);
    std::string err;
    if (!next_dsp->load_ir_directory(g_ir_dir, &err)) {
        return JNI_FALSE;
    }
    next_dsp->set_skip_silent_channels(g_skip_silent.load(std::memory_order_relaxed));
    if (g_has_settings) {
        next_dsp->update_settings(g_last_settings, true);
    }
    g_mode = next_mode;
    g_dsp = next_dsp;
    g_oboe = std::make_unique<ozix::android::OboeEngine>(g_dsp);
    g_oboe->set_auto_bypass(g_auto_bypass.load(std::memory_order_relaxed));
    if (was_running) {
        g_oboe->start();
    }
    return JNI_TRUE;
}

JNIEXPORT void JNICALL
Java_com_ozix_spatial_dsp_OzixNative_updateSettings(
    JNIEnv* env, jobject /*thiz*/,
    jboolean enabled,
    jdoubleArray eq_gains,
    jdouble preamp_db,
    jboolean auto_headroom,
    jboolean center_reference,
    jdouble output_gain_db,
    jboolean spatial_enabled,
    jboolean bass_boost,
    jdouble bass_boost_level,
    jboolean normalization,
    jdouble normalization_level,
    jboolean vocal_clarity,
    jdouble vocal_clarity_level,
    jdoubleArray channel_gains,
    jdouble distance) {

    std::lock_guard<std::mutex> lock(g_mutex);
    ozix::Settings s;
    s.enabled = enabled == JNI_TRUE;
    s.preamp_db = preamp_db;
    s.auto_headroom = auto_headroom == JNI_TRUE;
    s.center_reference = center_reference == JNI_TRUE;
    s.output_gain_db = output_gain_db;
    s.spatial_enabled = spatial_enabled == JNI_TRUE;
    s.bass_boost = bass_boost == JNI_TRUE;
    s.bass_boost_level = bass_boost_level;
    s.normalization = normalization == JNI_TRUE;
    s.normalization_level = normalization_level;
    s.vocal_clarity = vocal_clarity == JNI_TRUE;
    s.vocal_clarity_level = vocal_clarity_level;
    s.distance = distance;

    if (eq_gains && env->GetArrayLength(eq_gains) == ozix::kNumEqBands) {
        env->GetDoubleArrayRegion(eq_gains, 0, ozix::kNumEqBands, s.gains_db.data());
    }
    if (channel_gains && env->GetArrayLength(channel_gains) == ozix::kNumInputChannels) {
        env->GetDoubleArrayRegion(channel_gains, 0, ozix::kNumInputChannels, s.channel_gains_db.data());
    }
    g_last_settings = s;
    g_has_settings = true;
    if (g_dsp) {
        g_dsp->update_settings(s, false);
    }
}

JNIEXPORT void JNICALL
Java_com_ozix_spatial_dsp_OzixNative_processInterleaved(
    JNIEnv* env, jobject /*thiz*/,
    jfloatArray input, jint input_channels, jfloatArray output_stereo, jint num_frames) {
    if (!input || !output_stereo || num_frames <= 0) return;

    std::shared_ptr<ozix::OzixEngine> dsp;
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        dsp = g_dsp;
    }

    jfloat* in_ptr = env->GetFloatArrayElements(input, nullptr);
    jfloat* out_ptr = env->GetFloatArrayElements(output_stereo, nullptr);

    if (g_auto_bypass.load(std::memory_order_relaxed) || !dsp) {
        // Clean stereo pass-through (FL/FR) when auto-bypassed (e.g. built-in speaker).
        for (jint i = 0; i < num_frames; ++i) {
            out_ptr[i * 2] = in_ptr[i * input_channels];
            out_ptr[i * 2 + 1] = (input_channels >= 2) ? in_ptr[i * input_channels + 1] : in_ptr[i * input_channels];
        }
    } else {
        dsp->process_interleaved(in_ptr, input_channels, out_ptr, static_cast<std::size_t>(num_frames));
    }

    env->ReleaseFloatArrayElements(input, in_ptr, JNI_ABORT);
    env->ReleaseFloatArrayElements(output_stereo, out_ptr, 0);
}

JNIEXPORT jboolean JNICALL
Java_com_ozix_spatial_dsp_OzixNative_startOboe(JNIEnv* /*env*/, jobject /*thiz*/) {
    std::lock_guard<std::mutex> lock(g_mutex);
    return (g_oboe && g_oboe->start()) ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT void JNICALL
Java_com_ozix_spatial_dsp_OzixNative_stopOboe(JNIEnv* /*env*/, jobject /*thiz*/) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_oboe) g_oboe->stop();
}

JNIEXPORT void JNICALL
Java_com_ozix_spatial_dsp_OzixNative_pushCaptureStereo(
    JNIEnv* env, jobject /*thiz*/, jfloatArray interleaved_stereo, jint num_frames) {
    if (!g_oboe || !interleaved_stereo || num_frames <= 0) return;
    jfloat* ptr = env->GetFloatArrayElements(interleaved_stereo, nullptr);
    g_oboe->push_stereo_pcm(ptr, static_cast<std::size_t>(num_frames));
    env->ReleaseFloatArrayElements(interleaved_stereo, ptr, JNI_ABORT);
}

JNIEXPORT void JNICALL
Java_com_ozix_spatial_dsp_OzixNative_setAutoBypass(JNIEnv* /*env*/, jobject /*thiz*/, jboolean bypass) {
    const bool b = (bypass == JNI_TRUE);
    g_auto_bypass.store(b, std::memory_order_relaxed);
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_oboe) g_oboe->set_auto_bypass(b);
}

JNIEXPORT void JNICALL
Java_com_ozix_spatial_dsp_OzixNative_setSkipSilentChannels(JNIEnv* /*env*/, jobject /*thiz*/, jboolean skip) {
    const bool s = (skip == JNI_TRUE);
    g_skip_silent.store(s, std::memory_order_relaxed);
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_dsp) g_dsp->set_skip_silent_channels(s);
}

JNIEXPORT jdoubleArray JNICALL
Java_com_ozix_spatial_dsp_OzixNative_getStats(JNIEnv* env, jobject /*thiz*/) {
    jdoubleArray res = env->NewDoubleArray(4);
    jdouble vals[4] = {0.0, 0.0, 0.0, 0.0};
    std::shared_ptr<ozix::OzixEngine> dsp;
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        dsp = g_dsp;
    }
    if (dsp) {
        auto st = dsp->stats();
        vals[0] = static_cast<jdouble>(st.frames_processed);
        vals[1] = static_cast<jdouble>(st.skipped_channel_blocks);
        vals[2] = static_cast<jdouble>(st.total_channel_blocks);
        vals[3] = st.using_neon ? 1.0 : 0.0;
    }
    env->SetDoubleArrayRegion(res, 0, 4, vals);
    return res;
}

} // extern "C"
