package com.ozix.spatial.dsp

object OzixNative {
    init {
        System.loadLibrary("ozix_jni")
    }

    external fun init(irDir: String, mode: Int): Boolean
    external fun setProcessingMode(mode: Int): Boolean

    external fun updateSettings(
        enabled: Boolean,
        eqGains: DoubleArray,
        preampDb: Double,
        autoHeadroom: Boolean,
        centerReference: Boolean,
        outputGainDb: Double,
        spatialEnabled: Boolean,
        bassBoost: Boolean,
        bassBoostLevel: Double,
        normalization: Boolean,
        normalizationLevel: Double,
        vocalClarity: Boolean,
        vocalClarityLevel: Double,
        channelGains: DoubleArray,
        distance: Double
    )

    external fun processInterleaved(
        input: FloatArray,
        inputChannels: Int,
        outputStereo: FloatArray,
        numFrames: Int
    )

    external fun startOboe(): Boolean
    external fun stopOboe()
    external fun pushCaptureStereo(interleavedStereo: FloatArray, numFrames: Int)
    external fun setAutoBypass(bypass: Boolean)
    external fun setSkipSilentChannels(skip: Boolean)

    /** Returns [framesProcessed, skippedChannelBlocks, totalChannelBlocks, usingNeon (0/1)] */
    external fun getStats(): DoubleArray

    fun pushSettings(s: OzixSettings) {
        updateSettings(
            enabled = s.enabled,
            eqGains = s.gainsDb.toDoubleArray(),
            preampDb = s.preampDb,
            autoHeadroom = s.autoHeadroom,
            centerReference = s.centerReference,
            outputGainDb = s.outputGainDb,
            spatialEnabled = s.spatialEnabled,
            bassBoost = s.bassBoost,
            bassBoostLevel = s.bassBoostLevel,
            normalization = s.normalization,
            normalizationLevel = s.normalizationLevel,
            vocalClarity = s.vocalClarity,
            vocalClarityLevel = s.vocalClarityLevel,
            channelGains = s.channelGainsDb.toDoubleArray(),
            distance = s.distance
        )
    }
}
