package com.ozix.spatial

import android.app.Application
import com.ozix.spatial.dsp.OzixNative
import java.io.File

class OzixApp : Application() {
    override fun onCreate() {
        super.onCreate()
        val irDir = extractIrAssetsIfNeeded()
        OzixNative.init(irDir.absolutePath, 0)
    }

    private fun extractIrAssetsIfNeeded(): File {
        val targetDir = File(filesDir, "ir_thx_hammerhead")
        if (!targetDir.exists()) targetDir.mkdirs()
        val files = listOf("FL.wav", "FR.wav", "FC.wav", "LFE.wav", "BL.wav", "BR.wav", "SL.wav", "SR.wav")
        for (name in files) {
            val out = File(targetDir, name)
            if (!out.exists()) {
                assets.open("ir_thx_hammerhead/$name").use { input ->
                    out.outputStream().use { output -> input.copyTo(output) }
                }
            }
        }
        return targetDir
    }
}
