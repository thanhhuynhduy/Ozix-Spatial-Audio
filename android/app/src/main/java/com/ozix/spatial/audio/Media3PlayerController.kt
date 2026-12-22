package com.ozix.spatial.audio

import android.content.Context
import android.net.Uri
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.audio.AudioSink
import androidx.media3.exoplayer.audio.DefaultAudioSink

/**
 * Phase 2: In-App Media3 player supporting local stereo and 5.1/7.1 WAV/FLAC test files
 * routed through OzixAudioProcessor (C++17 ozix-dsp engine).
 */
@UnstableApi
class Media3PlayerController(context: Context) {

    private val ozixProcessor = OzixAudioProcessor()

    val player: ExoPlayer = ExoPlayer.Builder(context, object : DefaultRenderersFactory(context) {
        override fun buildAudioSink(
            ctx: Context,
            enableFloatOutput: Boolean,
            enableAudioTrackPlaybackParams: Boolean
        ): AudioSink {
            return DefaultAudioSink.Builder(ctx)
                .setAudioProcessors(arrayOf(ozixProcessor))
                .setEnableFloatOutput(true)
                .build()
        }
    }).build()

    fun playUri(uri: Uri) {
        player.setMediaItem(MediaItem.fromUri(uri))
        player.prepare()
        player.play()
    }

    fun togglePlayPause() {
        if (player.isPlaying) player.pause() else player.play()
    }

    fun stop() {
        player.stop()
    }

    fun release() {
        player.release()
    }
}
