package com.ozix.spatial.dsp

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Schema v5 settings — fully compatible with Linux ~/.config/blackshark-spatial/settings-v4.json.
 */
data class OzixSettings(
    val enabled: Boolean = true,
    val gainsDb: List<Double> = List(10) { 0.0 },
    val preampDb: Double = 0.0,
    val autoHeadroom: Boolean = true,
    val centerReference: Boolean = true,
    val outputGainDb: Double = 0.0,
    val spatialEnabled: Boolean = true,
    val bassBoost: Boolean = false,
    val bassBoostLevel: Double = 55.0,
    val normalization: Boolean = false,
    val normalizationLevel: Double = 55.0,
    val vocalClarity: Boolean = false,
    val vocalClarityLevel: Double = 55.0,
    val channelGainsDb: List<Double> = List(8) { 0.0 },
    val distance: Double = 53.0
) {
    companion object {
        val FREQ_LABELS = listOf("31", "63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k")
        val CHANNEL_LABELS = listOf("FL", "FR", "FC", "LFE", "RL", "RR", "SL", "SR")
        val MUSIC_PRESET_GAINS = listOf(6.6, 8.4, 6.7, 3.2, 1.8, 3.0, 4.9, 6.3, 5.8, 2.3)
    }
}

class SettingsStore(private val context: Context) {
    private val file = File(context.filesDir, "settings-v4.json")

    fun load(): OzixSettings {
        if (!file.exists()) return OzixSettings()
        return runCatching {
            val root = JSONObject(file.readText(Charsets.UTF_8))
            val cur = root.optJSONObject("current") ?: return OzixSettings()
            OzixSettings(
                enabled = cur.optBoolean("enabled", true),
                gainsDb = cur.optJSONArray("gains_db").toDoubleList(10, 0.0),
                preampDb = cur.optDouble("preamp_db", 0.0),
                autoHeadroom = cur.optBoolean("auto_headroom", true),
                centerReference = cur.optBoolean("center_reference", true),
                outputGainDb = cur.optDouble("output_gain_db", 0.0),
                spatialEnabled = cur.optBoolean("spatial_enabled", true),
                bassBoost = cur.optBoolean("bass_boost", false),
                bassBoostLevel = cur.optDouble("bass_boost_level", 55.0),
                normalization = cur.optBoolean("normalization", false),
                normalizationLevel = cur.optDouble("normalization_level", 55.0),
                vocalClarity = cur.optBoolean("vocal_clarity", false),
                vocalClarityLevel = cur.optDouble("vocal_clarity_level", 55.0),
                channelGainsDb = cur.optJSONArray("channel_gains_db").toDoubleList(8, 0.0),
                distance = cur.optDouble("distance", 53.0)
            )
        }.getOrDefault(OzixSettings())
    }

    fun save(settings: OzixSettings) {
        val cur = JSONObject().apply {
            put("enabled", settings.enabled)
            put("gains_db", JSONArray(settings.gainsDb))
            put("preamp_db", settings.preampDb)
            put("auto_headroom", settings.autoHeadroom)
            put("center_reference", settings.centerReference)
            put("output_gain_db", settings.outputGainDb)
            put("spatial_enabled", settings.spatialEnabled)
            put("bass_boost", settings.bassBoost)
            put("bass_boost_level", settings.bassBoostLevel)
            put("normalization", settings.normalization)
            put("normalization_level", settings.normalizationLevel)
            put("vocal_clarity", settings.vocalClarity)
            put("vocal_clarity_level", settings.vocalClarityLevel)
            put("channel_gains_db", JSONArray(settings.channelGainsDb))
            put("distance", settings.distance)
        }
        val doc = JSONObject().apply {
            put("schema", 5)
            put("current", cur)
            put("presets", JSONObject())
        }
        val tmp = File(context.filesDir, ".settings-v4.tmp")
        tmp.writeText(doc.toString(2) + "\n", Charsets.UTF_8)
        tmp.renameTo(file)
    }

    private fun JSONArray?.toDoubleList(size: Int, default: Double): List<Double> {
        if (this == null || length() != size) return List(size) { default }
        return List(size) { optDouble(it, default) }
    }
}
