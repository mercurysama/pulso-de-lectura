package {{ cookiecutter.org_name_2 }}.{{ cookiecutter.package_name }}

import android.content.Intent
import android.media.AudioManager
import android.media.ToneGenerator
import android.net.Uri
import android.os.Bundle
import android.os.Build
import android.os.FileObserver
import android.provider.OpenableColumns
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.widget.Toast
import io.flutter.embedding.android.FlutterFragmentActivity
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.UUID
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit

class MainActivity : FlutterFragmentActivity() {
    companion object {
        private const val MAX_BYTES = 35L * 1024L * 1024L
        private const val EXIT_MARKER = ".pulso-exit"
        private const val SOFT_TONE_MARKER = ".pulso-tone-soft"
        private const val DOUBLE_TONE_MARKER = ".pulso-tone-double"
        private val executor = ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS, ArrayBlockingQueue(4)
        )
    }

    private var exitObserver: FileObserver? = null
    private var pomodoroTone: ToneGenerator? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enterImmersiveMode()
        if (savedInstanceState == null) receiveBook(intent)
    }

    override fun onPostResume() {
        // Flutter restores its system UI settings during super.onPostResume().
        super.onPostResume()
        enterImmersiveMode()
        startWatchingForExit()
    }

    override fun onPause() {
        exitObserver?.stopWatching()
        exitObserver = null
        pomodoroTone?.release()
        pomodoroTone = null
        super.onPause()
    }

    @Suppress("DEPRECATION")
    private fun startWatchingForExit() {
        if (exitObserver != null) return
        // Same app-private directory as FLET_APP_STORAGE_DATA.
        val root = File(filesDir, "data")
        if (!root.isDirectory && !root.mkdirs() && !root.isDirectory) return
        val markers = setOf(EXIT_MARKER, SOFT_TONE_MARKER, DOUBLE_TONE_MARKER)
        // Discard requests left over from a process that stopped watching.
        markers.forEach { File(root, it).delete() }
        exitObserver = object : FileObserver(root.absolutePath, FileObserver.MOVED_TO) {
            override fun onEvent(event: Int, path: String?) {
                if (path == null || path !in markers || (event and FileObserver.MOVED_TO) == 0) return
                runOnUiThread {
                    if (exitObserver !== this || isFinishing || isDestroyed) return@runOnUiThread
                    if (!File(root, path).delete()) return@runOnUiThread
                    if (path == EXIT_MARKER) finish() else playPomodoroTone(path == DOUBLE_TONE_MARKER)
                }
            }
        }.also { it.startWatching() }
    }

    private fun playPomodoroTone(double: Boolean) {
        try {
            pomodoroTone?.release()
            val tone = ToneGenerator(AudioManager.STREAM_MUSIC, 45)
            pomodoroTone = tone
            tone.startTone(
                if (double) ToneGenerator.TONE_PROP_BEEP2 else ToneGenerator.TONE_PROP_BEEP,
                if (double) 350 else 160
            )
            window.decorView.postDelayed({
                if (pomodoroTone === tone) {
                    tone.release()
                    pomodoroTone = null
                }
            }, 450)
        } catch (_: RuntimeException) {
            // Audio is optional; it must never interrupt reading.
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) enterImmersiveMode()
    }

    @Suppress("DEPRECATION")
    private fun enterImmersiveMode() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.insetsController?.let { controller ->
                controller.systemBarsBehavior =
                    WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                controller.hide(WindowInsets.Type.systemBars())
            }
        } else {
            val decor = window.decorView
            decor.systemUiVisibility = decor.systemUiVisibility or
                (View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        receiveBook(intent)
    }

    private fun receiveBook(intent: Intent?) {
        if (intent?.action != Intent.ACTION_VIEW) return
        val extension = when (intent.type) {
            "application/pdf" -> "pdf"
            "application/epub+zip" -> "epub"
            else -> return
        }
        val fallbackName = "Documento." + extension
        val uri = intent.data ?: return
        if (uri.scheme != "content") return
        val ctx = applicationContext
        try {
            executor.execute {
                val root = File(ctx.filesDir, "data/android_pdf_inbox")
                if (!root.isDirectory && !root.mkdirs() && !root.isDirectory) return@execute
                val cutoff = System.currentTimeMillis() - 24L * 60L * 60L * 1000L
                root.listFiles()?.filter {
                    (it.name.startsWith("tmp-") || it.name.startsWith("ready-")) &&
                    it.lastModified() < cutoff
                }?.forEach { it.deleteRecursively() }
                val id = System.currentTimeMillis().toString() + "-" + UUID.randomUUID().toString()
                val staging = File(root, "tmp-" + id)
                if (!staging.mkdir()) return@execute
                val payload = File(staging, "document.bin")
                try {
                    val name = try {
                        ctx.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                            ?.use { if (it.moveToFirst()) it.getString(0) else null }
                            ?.take(200)?.takeIf { it.isNotBlank() } ?: fallbackName
                    } catch (_: Exception) { fallbackName }
                    var error: String? = null
                    try {
                        val stream = ctx.contentResolver.openInputStream(uri) ?: throw IOException()
                        stream.use { input ->
                            payload.outputStream().use { output ->
                                val buffer = ByteArray(65536)
                                var total = 0L
                                while (true) {
                                    val count = input.read(buffer)
                                    if (count == -1) break
                                    total += count
                                    if (total > MAX_BYTES) {
                                        error = "too_large"
                                        break
                                    }
                                    output.write(buffer, 0, count)
                                }
                            }
                        }
                    } catch (_: Exception) {
                        error = "unreadable"
                    }
                    if (error != null) payload.delete()
                    val metadata = JSONObject().put("name", name).put("format", extension)
                    if (error != null) metadata.put("error", error)
                    File(staging, "document.json").writeText(metadata.toString(), Charsets.UTF_8)
                    if (!staging.renameTo(File(root, "ready-" + id))) throw IOException()
                } catch (_: Exception) {
                    staging.deleteRecursively()
                    runOnUiThread {
                        Toast.makeText(ctx, "No se pudo abrir ese libro.", Toast.LENGTH_SHORT).show()
                    }
                }
            }
        } catch (_: RejectedExecutionException) {
            Toast.makeText(ctx, "Espera a que terminen de abrirse los libros.", Toast.LENGTH_SHORT).show()
        }
    }
}
