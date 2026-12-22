package com.ozix.spatial.audio

import android.content.Context
import android.media.AudioDeviceCallback
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

enum class RouteKind {
    USB_DAC,
    WIRED_HEADSET,
    BLUETOOTH,
    SPEAKER,
}

data class AudioRouteState(
    val kind: RouteKind = RouteKind.SPEAKER,
    val label: String = "Device Speaker",
    val autoBypassRecommended: Boolean = true
)

/**
 * Phase 4: Dynamic audio route detection (USB-C DAC, wired 3.5 mm, Bluetooth A2DP/LE, speaker).
 * Automatically recommends bypass when switching to built-in speakers or unplugging headphones.
 */
class AudioDeviceMonitor(context: Context) {

    private val audioManager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private val _route = MutableStateFlow(currentRoute())
    val route: StateFlow<AudioRouteState> = _route

    private val callback = object : AudioDeviceCallback() {
        override fun onAudioDevicesAdded(addedDevices: Array<out AudioDeviceInfo>) {
            _route.value = currentRoute()
        }

        override fun onAudioDevicesRemoved(removedDevices: Array<out AudioDeviceInfo>) {
            _route.value = currentRoute()
        }
    }

    fun start() {
        audioManager.registerAudioDeviceCallback(callback, Handler(Looper.getMainLooper()))
        _route.value = currentRoute()
    }

    fun stop() {
        audioManager.unregisterAudioDeviceCallback(callback)
    }

    private fun currentRoute(): AudioRouteState {
        val outputs = audioManager.getDevices(AudioManager.GET_DEVICES_OUTPUTS)
        outputs.firstOrNull {
            it.type == AudioDeviceInfo.TYPE_USB_HEADSET || it.type == AudioDeviceInfo.TYPE_USB_DEVICE
        }?.let {
            return AudioRouteState(RouteKind.USB_DAC, it.productName?.toString().orEmpty().ifBlank { "USB Audio DAC" }, false)
        }
        outputs.firstOrNull {
            it.type == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || it.type == AudioDeviceInfo.TYPE_WIRED_HEADSET
        }?.let {
            return AudioRouteState(RouteKind.WIRED_HEADSET, "Wired Headphones", false)
        }
        outputs.firstOrNull {
            it.type == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP || it.type == AudioDeviceInfo.TYPE_BLE_HEADSET
        }?.let {
            return AudioRouteState(RouteKind.BLUETOOTH, it.productName?.toString().orEmpty().ifBlank { "Bluetooth Audio" }, false)
        }
        return AudioRouteState(RouteKind.SPEAKER, "Built-in Speaker (auto-bypass)", true)
    }
}
