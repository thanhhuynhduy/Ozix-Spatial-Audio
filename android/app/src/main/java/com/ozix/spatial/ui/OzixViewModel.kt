package com.ozix.spatial.ui

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.media3.common.util.UnstableApi
import com.ozix.spatial.audio.AudioDeviceMonitor
import com.ozix.spatial.audio.AudioRouteState
import com.ozix.spatial.audio.Media3PlayerController
import com.ozix.spatial.audio.PlaybackCaptureService
import com.ozix.spatial.audio.SystemEqEngine
import com.ozix.spatial.audio.SystemEqState
import com.ozix.spatial.dsp.OzixNative
import com.ozix.spatial.dsp.OzixSettings
import com.ozix.spatial.dsp.SettingsStore
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach

@UnstableApi
class OzixViewModel(application: Application) : AndroidViewModel(application) {

    private val store = SettingsStore(application)
    private val deviceMonitor = AudioDeviceMonitor(application)
    private val systemEqEngine = SystemEqEngine(application)
    val playerController = Media3PlayerController(application)

    private val _settings = MutableStateFlow(store.load())
    val settings: StateFlow<OzixSettings> = _settings

    private val _skipSilentChannels = MutableStateFlow(true)
    val skipSilentChannels: StateFlow<Boolean> = _skipSilentChannels

    // 0 = Classic (7.1 FIR, 0.95 ceiling), 1 = Music (2-oct EQ, 0.92 ceiling)
    private val _processingMode = MutableStateFlow(0)
    val processingMode: StateFlow<Int> = _processingMode

    val routeState: StateFlow<AudioRouteState> = deviceMonitor.route
    val captureStatus: StateFlow<PlaybackCaptureService.CaptureStatus> = PlaybackCaptureService.status
    val systemEqState: StateFlow<SystemEqState> = systemEqEngine.state

    init {
        OzixNative.pushSettings(_settings.value)
        systemEqEngine.applySettings(_settings.value)
        deviceMonitor.start()
        deviceMonitor.route
            .onEach { route ->
                OzixNative.setAutoBypass(route.autoBypassRecommended)
                systemEqEngine.setBypassed(route.autoBypassRecommended)
            }
            .launchIn(viewModelScope)
    }

    fun updateSettings(transform: (OzixSettings) -> OzixSettings) {
        val next = transform(_settings.value)
        _settings.value = next
        store.save(next)
        OzixNative.pushSettings(next)
        systemEqEngine.applySettings(next)
    }

    fun setSystemEqEnabled(enabled: Boolean) {
        systemEqEngine.setEnabled(enabled)
    }

    fun setSkipSilentChannels(enabled: Boolean) {
        _skipSilentChannels.value = enabled
        OzixNative.setSkipSilentChannels(enabled)
    }

    fun setProcessingMode(mode: Int) {
        if (OzixNative.setProcessingMode(mode)) {
            _processingMode.value = mode
        }
    }

    fun loadAndPlayUri(uri: Uri) {
        playerController.playUri(uri)
    }

    fun applyMusicPreset() {
        updateSettings { it.copy(enabled = true, gainsDb = OzixSettings.MUSIC_PRESET_GAINS) }
    }

    fun flattenEq() {
        updateSettings { it.copy(gainsDb = List(10) { 0.0 }) }
    }

    fun resetCalibration() {
        updateSettings { it.copy(centerReference = true, distance = 53.0, channelGainsDb = List(8) { 0.0 }) }
    }

    override fun onCleared() {
        systemEqEngine.release()
        deviceMonitor.stop()
        playerController.release()
        super.onCleared()
    }
}
