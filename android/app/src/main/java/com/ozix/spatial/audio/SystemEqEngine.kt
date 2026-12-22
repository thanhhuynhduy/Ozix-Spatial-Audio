package com.ozix.spatial.audio

import android.Manifest
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.media.audiofx.AudioEffect
import android.media.audiofx.DynamicsProcessing
import android.util.Log
import androidx.core.content.ContextCompat
import com.ozix.spatial.dsp.OzixSettings
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlin.math.max
import kotlin.math.min

data class SystemEqState(
    val enabled: Boolean = false,
    val globalAttached: Boolean = false,
    val sessionCount: Int = 0,
    val statusText: String = "Off"
)

/**
 * Poweramp-style system-wide EQ using Android's built-in DynamicsProcessing AudioEffect (API 28+).
 * Attaches via:
 *   1) Global mix session 0 (when ROM permits)
 *   2) ACTION_OPEN_AUDIO_EFFECT_CONTROL_SESSION broadcasts (Spotify, VLC, Poweramp, etc.)
 *   3) Advanced Player Tracking via `dumpsys audio` (requires DUMP permission via adb,
 *      enabling automatic attachment to YouTube and other players that don't broadcast sessions).
 */
class SystemEqEngine(private val context: Context) {

    private val _state = MutableStateFlow(SystemEqState())
    val state: StateFlow<SystemEqState> = _state

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var pollJob: Job? = null

    private val effects = mutableMapOf<Int, DynamicsProcessing>()
    private var enabled = false
    private var bypassed = false
    private var globalBlocked = false
    private var hasDumpPermission = false
    private var currentSettings = OzixSettings()
    private var receiverRegistered = false

    private val sessionReceiver = object : BroadcastReceiver() {
        override fun onReceive(ctx: Context, intent: Intent) {
            val sessionId = intent.getIntExtra(AudioEffect.EXTRA_AUDIO_SESSION, AudioEffect.ERROR_BAD_VALUE)
            if (sessionId == AudioEffect.ERROR_BAD_VALUE || sessionId <= 0) return
            when (intent.action) {
                AudioEffect.ACTION_OPEN_AUDIO_EFFECT_CONTROL_SESSION -> {
                    Log.i(TAG, "Broadcast opened audio session: $sessionId")
                    if (enabled) attachSession(sessionId)
                }
                AudioEffect.ACTION_CLOSE_AUDIO_EFFECT_CONTROL_SESSION -> {
                    Log.i(TAG, "Broadcast closed audio session: $sessionId")
                    detachSession(sessionId)
                }
            }
            publishState()
        }
    }

    fun setEnabled(enable: Boolean) {
        if (enabled == enable) return
        enabled = enable
        globalBlocked = false
        hasDumpPermission = context.checkSelfPermission(Manifest.permission.DUMP) == PackageManager.PERMISSION_GRANTED

        if (enable) {
            registerReceiver()
            if (!attachSession(0)) {
                globalBlocked = true
            }
            if (hasDumpPermission) {
                startDumpPolling()
            } else {
                Log.i(TAG, "DUMP permission not granted; broadcast session tracking active only.")
            }
        } else {
            stopDumpPolling()
            unregisterReceiver()
            detachAll()
        }
        publishState()
    }

    fun setBypassed(bypass: Boolean) {
        if (bypassed == bypass) return
        bypassed = bypass
        synchronized(effects) {
            effects.values.forEach { dp ->
                runCatching { dp.enabled = !bypassed }
            }
        }
        publishState()
    }

    fun applySettings(settings: OzixSettings) {
        currentSettings = settings
        synchronized(effects) {
            effects.values.forEach { dp ->
                applyToEffect(dp, settings)
            }
        }
    }

    fun release() {
        enabled = false
        stopDumpPolling()
        unregisterReceiver()
        detachAll()
        scope.cancel()
        publishState()
    }

    private fun startDumpPolling() {
        stopDumpPolling()
        pollJob = scope.launch {
            while (isActive && enabled) {
                val activeSessions = queryActiveMediaSessions()
                synchronized(effects) {
                    activeSessions.forEach { sid ->
                        if (!effects.containsKey(sid)) {
                            attachSession(sid)
                        }
                    }
                    // Keep global (0) if attached; clean up stale sessions no longer started
                    val stale = effects.keys.filter { it > 0 && it !in activeSessions }
                    stale.forEach { detachSession(it) }
                }
                publishState()
                delay(1500)
            }
        }
    }

    private fun stopDumpPolling() {
        pollJob?.cancel()
        pollJob = null
    }

    private fun queryActiveMediaSessions(): Set<Int> {
        val result = mutableSetOf<Int>()
        runCatching {
            val proc = ProcessBuilder("dumpsys", "audio").start()
            val text = proc.inputStream.bufferedReader().readText()
            proc.waitFor()
            for (line in text.lineSequence()) {
                if (!line.contains("AudioPlaybackConfiguration")) continue
                if (!line.contains("state:started")) continue
                if (!line.contains("USAGE_MEDIA") && !line.contains("USAGE_GAME")) continue
                val match = SESSION_REGEX.find(line) ?: continue
                val sid = match.groupValues[1].toIntOrNull() ?: continue
                if (sid > 0) result.add(sid)
            }
        }.onFailure { err ->
            Log.w(TAG, "dumpsys audio poll failed: ${err.message}")
        }
        return result
    }

    private fun attachSession(sessionId: Int): Boolean {
        synchronized(effects) {
            if (effects.containsKey(sessionId)) {
                effects[sessionId]?.let { applyToEffect(it, currentSettings) }
                return true
            }
            return runCatching {
                val config = DynamicsProcessing.Config.Builder(
                    DynamicsProcessing.VARIANT_FAVOR_FREQUENCY_RESOLUTION,
                    CHANNEL_COUNT,
                    true, BAND_COUNT,   // Pre-EQ: 10 bands
                    false, 0,           // Multi-band compressor: off
                    false, 0,           // Post-EQ: off
                    true                // Limiter: on
                ).build()

                val dp = DynamicsProcessing(PRIORITY, sessionId, config)
                applyToEffect(dp, currentSettings)
                dp.enabled = !bypassed
                effects[sessionId] = dp
                Log.i(TAG, "DynamicsProcessing ATTACHED to session=$sessionId (enabled=${dp.enabled})")
                true
            }.onFailure { err ->
                Log.w(TAG, "Cannot attach DynamicsProcessing to session=$sessionId: ${err.message}")
                false
            }.getOrDefault(false)
        }
    }

    private fun detachSession(sessionId: Int) {
        synchronized(effects) {
            effects.remove(sessionId)?.let { dp ->
                runCatching {
                    dp.enabled = false
                    dp.release()
                    Log.i(TAG, "Detached DynamicsProcessing from session=$sessionId")
                }
            }
        }
    }

    private fun detachAll() {
        synchronized(effects) {
            effects.values.forEach { dp ->
                runCatching {
                    dp.enabled = false
                    dp.release()
                }
            }
            effects.clear()
        }
    }

    private fun applyToEffect(dp: DynamicsProcessing, s: OzixSettings) {
        runCatching {
            val composed = composeGainsDb(s)
            val preEq = DynamicsProcessing.Eq(true, true, BAND_COUNT)
            for (i in 0 until BAND_COUNT) {
                preEq.setBand(
                    i,
                    DynamicsProcessing.EqBand(true, CUTOFF_FREQS[i], composed[i].toFloat())
                )
            }
            dp.setPreEqAllChannelsTo(preEq)

            // Loudness-matched headroom: compensate by mean band gain + 1.5 dB safety margin
            // instead of worst-case peak, so volume stays balanced when toggling the app ON/OFF.
            val meanDb = composed.average().coerceAtLeast(0.0)
            val autoHeadroom = if (s.autoHeadroom && meanDb > 0.0) -(meanDb + 1.5) else 0.0
            val preamp = if (s.enabled) s.preampDb else 0.0
            dp.setInputGainAllChannelsTo((preamp + autoHeadroom + s.outputGainDb).toFloat())

            val limiter = DynamicsProcessing.Limiter(
                true, true, 0, 1.5f, 80.0f, 20.0f, -0.5f, 0.0f
            )
            dp.setLimiterAllChannelsTo(limiter)
        }.onFailure { err ->
            Log.w(TAG, "Failed updating DynamicsProcessing params: ${err.message}")
        }
    }

    private fun composeGainsDb(s: OzixSettings): List<Double> {
        val out = if (s.enabled) s.gainsDb.toMutableList() else MutableList(BAND_COUNT) { 0.0 }
        if (s.bassBoost && s.bassBoostLevel > 0.0) {
            val scale = s.bassBoostLevel / 55.0
            for (i in 0 until BAND_COUNT) out[i] += BASS_BOOST_55[i] * scale
        }
        if (s.normalization && s.normalizationLevel > 0.0) {
            val scale = s.normalizationLevel / 55.0
            for (i in 0 until BAND_COUNT) out[i] += NORMALIZATION_55[i] * scale
        }
        if (s.vocalClarity && s.vocalClarityLevel > 0.0) {
            val scale = s.vocalClarityLevel / 55.0
            for (i in 0 until BAND_COUNT) out[i] += VOCAL_CLARITY_55[i] * scale
        }
        return out.map { max(-20.0, min(20.0, it)) }
    }

    private fun registerReceiver() {
        if (receiverRegistered) return
        val filter = IntentFilter().apply {
            addAction(AudioEffect.ACTION_OPEN_AUDIO_EFFECT_CONTROL_SESSION)
            addAction(AudioEffect.ACTION_CLOSE_AUDIO_EFFECT_CONTROL_SESSION)
        }
        ContextCompat.registerReceiver(context, sessionReceiver, filter, ContextCompat.RECEIVER_EXPORTED)
        receiverRegistered = true
    }

    private fun unregisterReceiver() {
        if (!receiverRegistered) return
        runCatching { context.unregisterReceiver(sessionReceiver) }
        receiverRegistered = false
    }

    private fun publishState() {
        val global: Boolean
        val appSessions: Int
        synchronized(effects) {
            global = effects.containsKey(0)
            appSessions = effects.keys.count { it > 0 }
        }
        val text = when {
            !enabled -> "Off"
            bypassed -> "Auto-bypassed (speaker)"
            global && appSessions > 0 -> "Active · Global + $appSessions app session(s)"
            global -> "Active · Global mix (all apps)"
            appSessions > 0 -> "Active · $appSessions live app session(s)"
            globalBlocked && hasDumpPermission -> "Tracking enabled · Play audio in any app"
            globalBlocked -> "Session 0 blocked by ROM · Grant DUMP via adb for YouTube"
            else -> "Waiting for music app session…"
        }
        _state.value = SystemEqState(enabled = enabled, globalAttached = global, sessionCount = appSessions, statusText = text)
    }

    companion object {
        private const val TAG = "OzixSystemEq"
        private const val PRIORITY = 100
        private const val CHANNEL_COUNT = 2
        private const val BAND_COUNT = 10
        private val SESSION_REGEX = Regex("""sessionId:(\d+)""")

        private val CUTOFF_FREQS = floatArrayOf(
            45f, 90f, 180f, 355f, 710f, 1420f, 2840f, 5680f, 11360f, 20000f
        )
        private val BASS_BOOST_55 = doubleArrayOf(5.03, 5.30, 3.62, -0.12, -0.20, -0.05, -0.01, 0.0, 0.0, 0.0)
        private val NORMALIZATION_55 = doubleArrayOf(4.16, 3.17, 2.41, 2.70, 2.76, 1.66, 1.17, 0.90, 1.74, 4.07)
        private val VOCAL_CLARITY_55 = doubleArrayOf(-0.03, -0.03, -0.16, -0.61, -2.03, 5.33, 7.52, 5.35, -1.88, -0.40)
    }
}
