package com.ozix.spatial

import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.core.content.ContextCompat
import androidx.media3.common.util.UnstableApi
import com.ozix.spatial.audio.PlaybackCaptureService
import com.ozix.spatial.ui.MainScreen
import com.ozix.spatial.ui.OzixTheme
import com.ozix.spatial.ui.OzixViewModel

@UnstableApi
class MainActivity : ComponentActivity() {

    private val viewModel: OzixViewModel by viewModels()

    private val pickAudioLauncher = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        uri?.let { viewModel.loadAndPlayUri(it) }
    }

    private val captureProjectionLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val data = result.data ?: return@registerForActivityResult
            val svc = Intent(this, PlaybackCaptureService::class.java).apply {
                action = PlaybackCaptureService.ACTION_START
                putExtra(PlaybackCaptureService.EXTRA_RESULT_CODE, result.resultCode)
                putExtra(PlaybackCaptureService.EXTRA_RESULT_DATA, data)
            }
            ContextCompat.startForegroundService(this, svc)
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            OzixTheme {
                MainScreen(
                    viewModel = viewModel,
                    onPickAudioFile = {
                        pickAudioLauncher.launch(arrayOf("audio/*"))
                    },
                    onStartCapture = {
                        val mpm = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                        captureProjectionLauncher.launch(mpm.createScreenCaptureIntent())
                    },
                    onStopCapture = {
                        val svc = Intent(this, PlaybackCaptureService::class.java).apply {
                            action = PlaybackCaptureService.ACTION_STOP
                        }
                        startService(svc)
                    }
                )
            }
        }
    }
}
