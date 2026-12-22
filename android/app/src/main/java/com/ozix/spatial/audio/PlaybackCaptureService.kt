package com.ozix.spatial.audio

import android.annotation.SuppressLint
import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioPlaybackCaptureConfiguration
import android.media.AudioRecord
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.ozix.spatial.dsp.OzixNative
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlin.math.abs

/**
 * Phase 3: Android 10+ (API 29+) AudioPlaybackCapture Foreground Service.
 * Captures system playback (excluding DRM/ALLOW_CAPTURE_BY_NONE apps), pushes stereo float PCM
 * into OboeEngine, and detects sustained digital silence to warn the user about DRM-blocked apps.
 */
class PlaybackCaptureService : Service() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var captureJob: Job? = null
    private var projection: MediaProjection? = null
    private var audioRecord: AudioRecord? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
    }

    @SuppressLint("MissingPermission")
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            stopCapture()
            stopSelf()
            return START_NOT_STICKY
        }

        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED)
            ?: Activity.RESULT_CANCELED
        val data = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent?.getParcelableExtra(EXTRA_RESULT_DATA, Intent::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent?.getParcelableExtra(EXTRA_RESULT_DATA)
        }

        if (resultCode != Activity.RESULT_OK || data == null) {
            _status.value = CaptureStatus.Error("MediaProjection permission denied")
            stopSelf()
            return START_NOT_STICKY
        }

        startForeground(NOTIF_ID, buildNotification("Ozix capturing system audio (Android 10+)"))
        val mpm = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        projection = mpm.getMediaProjection(resultCode, data)
        val proj = projection ?: run {
            _status.value = CaptureStatus.Error("Could not start MediaProjection")
            stopSelf()
            return START_NOT_STICKY
        }

        val captureConfig = AudioPlaybackCaptureConfiguration.Builder(proj)
            .addMatchingUsage(AudioAttributes.USAGE_MEDIA)
            .addMatchingUsage(AudioAttributes.USAGE_GAME)
            .build()

        val format = AudioFormat.Builder()
            .setEncoding(AudioFormat.ENCODING_PCM_FLOAT)
            .setSampleRate(48000)
            .setChannelMask(AudioFormat.CHANNEL_IN_STEREO)
            .build()

        val framesPerChunk = 256
        val minBuf = AudioRecord.getMinBufferSize(
            48000,
            AudioFormat.CHANNEL_IN_STEREO,
            AudioFormat.ENCODING_PCM_FLOAT
        ).coerceAtLeast(framesPerChunk * 2 * 4 * 4)

        audioRecord = AudioRecord.Builder()
            .setAudioPlaybackCaptureConfig(captureConfig)
            .setAudioFormat(format)
            .setBufferSizeInBytes(minBuf)
            .build()

        if (!OzixNative.startOboe()) {
            _status.value = CaptureStatus.Error("Failed to start Oboe audio output")
            stopCapture()
            stopSelf()
            return START_NOT_STICKY
        }

        audioRecord?.startRecording()
        _status.value = CaptureStatus.Active(drmSuspected = false)

        captureJob = scope.launch {
            val pcm = FloatArray(framesPerChunk * 2)
            var silentChunks = 0
            val silenceWarnThreshold = (48000 / framesPerChunk) * 3 // ~3 seconds

            while (true) {
                val read = audioRecord?.read(pcm, 0, pcm.size, AudioRecord.READ_BLOCKING) ?: break
                if (read <= 0) break

                var peak = 0.0f
                for (i in 0 until read) {
                    val v = abs(pcm[i])
                    if (v > peak) peak = v
                }
                if (peak < 1e-6f) {
                    silentChunks++
                    if (silentChunks >= silenceWarnThreshold) {
                        _status.value = CaptureStatus.Active(drmSuspected = true)
                    }
                } else {
                    silentChunks = 0
                    _status.value = CaptureStatus.Active(drmSuspected = false)
                }

                OzixNative.pushCaptureStereo(pcm, read / 2)
            }
        }

        return START_STICKY
    }

    private fun stopCapture() {
        captureJob?.cancel()
        captureJob = null
        audioRecord?.run {
            runCatching { stop() }
            release()
        }
        audioRecord = null
        OzixNative.stopOboe()
        projection?.stop()
        projection = null
        _status.value = CaptureStatus.Idle
    }

    override fun onDestroy() {
        stopCapture()
        scope.cancel()
        super.onDestroy()
    }

    private fun createNotificationChannel() {
        val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL_ID, "Ozix Audio Capture", NotificationManager.IMPORTANCE_LOW)
        )
    }

    private fun buildNotification(text: String): Notification =
        NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("Ozix Spatial Audio")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setOngoing(true)
            .build()

    sealed class CaptureStatus {
        data object Idle : CaptureStatus()
        data class Active(val drmSuspected: Boolean) : CaptureStatus()
        data class Error(val message: String) : CaptureStatus()
    }

    companion object {
        const val ACTION_START = "com.ozix.spatial.action.START_CAPTURE"
        const val ACTION_STOP = "com.ozix.spatial.action.STOP_CAPTURE"
        const val EXTRA_RESULT_CODE = "result_code"
        const val EXTRA_RESULT_DATA = "result_data"
        private const val CHANNEL_ID = "ozix_capture"
        private const val NOTIF_ID = 4101

        private val _status = MutableStateFlow<CaptureStatus>(CaptureStatus.Idle)
        val status: StateFlow<CaptureStatus> = _status
    }
}
