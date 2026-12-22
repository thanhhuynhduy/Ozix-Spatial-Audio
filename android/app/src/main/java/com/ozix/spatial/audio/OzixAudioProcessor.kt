package com.ozix.spatial.audio

import androidx.media3.common.C
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.AudioProcessor.AudioFormat
import androidx.media3.common.audio.BaseAudioProcessor
import androidx.media3.common.util.UnstableApi
import com.ozix.spatial.dsp.OzixNative
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.floor

/**
 * Phase 2+: Media3 AudioProcessor feeding decoded PCM (stereo, 5.1, or 7.1 WAV/FLAC/MP3)
 * into the native C++ OzixEngine and outputting 48 kHz stereo float32 PCM.
 * Includes a lightweight linear resampler so 44.1 kHz (and other rates) are processed
 * instead of silently bypassing DSP.
 */
@UnstableApi
class OzixAudioProcessor : BaseAudioProcessor() {

    private var inChannels = 2
    private var inRate = 48000
    private var inEncoding = C.ENCODING_PCM_16BIT

    override fun onConfigure(inputAudioFormat: AudioFormat): AudioFormat {
        inChannels = inputAudioFormat.channelCount
        inRate = inputAudioFormat.sampleRate
        inEncoding = inputAudioFormat.encoding
        if (inRate <= 0 ||
            (inChannels != 1 && inChannels != 2 && inChannels != 6 && inChannels != 8) ||
            (inEncoding != C.ENCODING_PCM_16BIT && inEncoding != C.ENCODING_PCM_FLOAT)
        ) {
            throw AudioProcessor.UnhandledAudioFormatException(inputAudioFormat)
        }
        return AudioFormat(TARGET_SAMPLE_RATE, 2, C.ENCODING_PCM_FLOAT)
    }

    override fun queueInput(inputBuffer: ByteBuffer) {
        val remaining = inputBuffer.remaining()
        if (remaining == 0) return

        val bytesPerSample = if (inEncoding == C.ENCODING_PCM_FLOAT) 4 else 2
        val inFrames = remaining / (bytesPerSample * inChannels)
        if (inFrames <= 0) return

        val inFloat = FloatArray(inFrames * inChannels)
        inputBuffer.order(ByteOrder.LITTLE_ENDIAN)
        if (inEncoding == C.ENCODING_PCM_FLOAT) {
            inputBuffer.asFloatBuffer().get(inFloat)
            inputBuffer.position(inputBuffer.position() + inFrames * inChannels * 4)
        } else {
            val sb = inputBuffer.asShortBuffer()
            for (i in inFloat.indices) {
                inFloat[i] = sb.get(i) / 32768.0f
            }
            inputBuffer.position(inputBuffer.position() + inFrames * inChannels * 2)
        }

        // Resample to 48 kHz if needed (e.g. 44.1 kHz MP3/FLAC)
        val dspInput: FloatArray
        val dspFrames: Int
        if (inRate == TARGET_SAMPLE_RATE) {
            dspInput = inFloat
            dspFrames = inFrames
        } else {
            val ratio = inRate.toDouble() / TARGET_SAMPLE_RATE.toDouble()
            dspFrames = (inFrames / ratio).toInt().coerceAtLeast(1)
            dspInput = FloatArray(dspFrames * inChannels)
            for (f in 0 until dspFrames) {
                val srcPos = f * ratio
                val i0 = floor(srcPos).toInt().coerceIn(0, inFrames - 1)
                val i1 = (i0 + 1).coerceIn(0, inFrames - 1)
                val frac = (srcPos - i0).toFloat()
                val base0 = i0 * inChannels
                val base1 = i1 * inChannels
                val dstBase = f * inChannels
                for (c in 0 until inChannels) {
                    val s0 = inFloat[base0 + c]
                    val s1 = inFloat[base1 + c]
                    dspInput[dstBase + c] = s0 + (s1 - s0) * frac
                }
            }
        }

        val outFloat = FloatArray(dspFrames * 2)
        OzixNative.processInterleaved(dspInput, inChannels, outFloat, dspFrames)

        val outBuf = replaceOutputBuffer(dspFrames * 2 * 4).order(ByteOrder.LITTLE_ENDIAN)
        outBuf.asFloatBuffer().put(outFloat)
        outBuf.position(outBuf.position() + dspFrames * 2 * 4)
        outBuf.flip()
    }

    companion object {
        private const val TARGET_SAMPLE_RATE = 48000
    }
}
