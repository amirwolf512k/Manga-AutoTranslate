package com.amirwolf.mangatranslator

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.SystemClock
import android.util.Log
import org.json.JSONArray
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.util.Locale

class MlKitOcrTest {
    @Test fun bundledRecognizers() {
        val failures = mutableListOf<String>()
        val cases = mapOf("latin" to "GOOD MORNING", "ko" to "안녕하세요",
                          "zh" to "今天天气很好", "ja" to "おはようございます")
        for ((script, text) in cases) {
            val bitmap = Bitmap.createBitmap(640, 172, Bitmap.Config.ARGB_8888)
            val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                textSize = 42f
                textLocale = Locale.forLanguageTag(if (script == "latin") "en" else script)
            }
            Canvas(bitmap).apply {
                drawColor(Color.WHITE)
                drawText(text, 32f, 64f, paint)
                drawText(text, 32f, 140f, paint)
            }
            val png = ByteArrayOutputStream().also {
                bitmap.compress(Bitmap.CompressFormat.PNG, 100, it)
            }.toByteArray()
            val pixels = IntArray(640 * 172)
            bitmap.getPixels(pixels, 0, 640, 0, 0, 640, 172)
            val gray = ByteArray(pixels.size) { pixels[it].toByte() }
            bitmap.recycle()
            var baseline = 0
            repeat(3) { run ->
                val mode = listOf("cold", "png", "gray")[run]
                val t = SystemClock.elapsedRealtime()
                val raw = if (run != 2) MlKitOcrBridge.recognize(png, script)
                          else MlKitOcrBridge.recognizeGray(gray, 640, 172, script)
                val elapsed = SystemClock.elapsedRealtime()-t
                val lines = JSONArray(raw)
                val recognized = (0 until lines.length()).map { lines.getJSONArray(it) }
                val exact = recognized.filter {
                    it.length()==10 && it.getDouble(1) in 0.0..1.0 &&
                        it.getString(0).replace(" ", "")==text.replace(" ", "")
                }
                // Low confidence routes to OpenOCR even when the text is exact.
                val fast = exact.count { it.getDouble(1) >= 0.76 }
                if (run == 1) baseline = fast
                Log.i("MangaOCRTest", "$script mode=$mode elapsedMs=$elapsed exact=${exact.size}/2 fast=$fast fallback=${2-fast} $raw")
                if (exact.size != 2 || fast < baseline) failures.add("$script run=$run $raw")
            }
        }
        assertTrue(failures.joinToString(), failures.isEmpty())
    }
}
