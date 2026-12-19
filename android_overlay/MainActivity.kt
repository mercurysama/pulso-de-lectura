package {{ cookiecutter.org_name_2 }}.{{ cookiecutter.package_name }}

import android.app.Activity
import android.app.AlertDialog
import android.app.KeyguardManager
import android.content.Intent
import android.content.Context
import android.content.ActivityNotFoundException
import android.content.pm.ActivityInfo
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.GestureDetector
import android.view.Gravity
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.WindowManager
import android.widget.TextView
import java.util.concurrent.atomic.AtomicReference
import android.media.AudioManager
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
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit

class MainActivity : FlutterFragmentActivity() {
    companion object {
        private const val MAX_BYTES = 35L * 1024L * 1024L
        private const val LOCK_MARKER = ".pulso-lock-request"
        private const val PICK_BOOK_MARKER = ".pulso-pick-book"
        private const val PICK_BOOK_REQUEST = 0x5042
        private const val EXIT_MARKER = ".pulso-exit"
        private const val ORIENTATION_MARKER = ".pulso-orientation"
        private val executor = ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS, ArrayBlockingQueue(4)
        )
    }

    private var exitObserver: FileObserver? = null
    private var pickerInFlight = false
    private var pomodoroObserver: FileObserver? = null
    private var pomodoroDrain: (() -> Unit)? = null
    private val pomodoroSweepHandler = Handler(Looper.getMainLooper())
    private val pomodoroSweep = object : Runnable {
        override fun run() {
            pomodoroDrain?.invoke()
            PomodoroFeedback.deliverIfDue(applicationContext)
            pomodoroSweepHandler.postDelayed(this, 250)
        }
    }
    private var consumingCatalogGesture = false

    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        val action = event.actionMasked
        if (action == MotionEvent.ACTION_DOWN) consumingCatalogGesture = false
        if (consumingCatalogGesture) {
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL)
                consumingCatalogGesture = false
            return true
        }
        if (action == MotionEvent.ACTION_POINTER_DOWN && event.pointerCount == 3 &&
            (0 until event.pointerCount).all { event.getToolType(it) == MotionEvent.TOOL_TYPE_FINGER } &&
            requestCatalogGesture()
        ) {
            consumingCatalogGesture = true
            val cancel = MotionEvent.obtain(event)
            try {
                cancel.action = MotionEvent.ACTION_CANCEL
                super.dispatchTouchEvent(cancel)
            } finally { cancel.recycle() }
            return true
        }
        return super.dispatchTouchEvent(event)
    }

    private fun requestCatalogGesture(): Boolean {
        val directory = File(filesDir, "data")
        val enabled = File(directory, ".pulso-reader-gestures")
        val temp = File(directory, ".pulso-reader-catalog.tmp")
        return try {
            val token = enabled.readText()
            if (token.length != 32) return false
            temp.writeText(token)
            temp.renameTo(File(directory, ".pulso-reader-catalog"))
        } catch (_: IOException) { false } finally { temp.delete() }
    }

    private fun applyReaderOrientation() {
        val prefs = File(filesDir, "data/reader-settings.json")
        val horizontal = runCatching {
            prefs.length() in 1L..8192L &&
                JSONObject(prefs.readText()).optString("orientation") == "Horizontal"
        }.getOrDefault(false)
        val mode = if (horizontal) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
            else ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        if (requestedOrientation != mode) requestedOrientation = mode
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        File(filesDir, "data/.pulso-reader-gestures").delete()
        super.onCreate(savedInstanceState)
        applyReaderOrientation()
        pickerInFlight = savedInstanceState?.getBoolean("pulsoBookPicker") ?: false
        enterImmersiveMode()
        volumeControlStream = AudioManager.STREAM_MUSIC
        watchPomodoroRequests()
        if (savedInstanceState == null) receiveBook(intent)
    }

    override fun onPostResume() {
        // Flutter restores its system UI settings during super.onPostResume().
        super.onPostResume()
        enterImmersiveMode()
        startWatchingForExit()
        applyReaderOrientation()
        PomodoroFeedback.refreshHandler(applicationContext)
        pomodoroSweepHandler.removeCallbacks(pomodoroSweep)
        pomodoroSweepHandler.post(pomodoroSweep)
    }

    override fun onPause() {
        pomodoroSweepHandler.removeCallbacks(pomodoroSweep)
        exitObserver?.stopWatching()
        exitObserver = null
        File(filesDir, "data/.pulso-reader-gestures").delete()
        super.onPause()
    }

    @Suppress("DEPRECATION")
    private fun startWatchingForExit() {
        if (exitObserver != null) return
        // Same app-private directory as FLET_APP_STORAGE_DATA.
        val root = File(filesDir, "data")
        if (!root.isDirectory && !root.mkdirs() && !root.isDirectory) return
        val markers = setOf(EXIT_MARKER, LOCK_MARKER, PICK_BOOK_MARKER, ORIENTATION_MARKER)
        markers.forEach { File(root, it).delete() }
        exitObserver = object : FileObserver(root.absolutePath, FileObserver.MOVED_TO) {
            override fun onEvent(event: Int, path: String?) {
                if (path == null || path !in markers || (event and FileObserver.MOVED_TO) == 0) return
                runOnUiThread {
                    if (exitObserver !== this || isFinishing || isDestroyed) return@runOnUiThread
                    val marker = File(root, path)
                    if (path == LOCK_MARKER) {
                        launchProtectedReading(marker)
                        return@runOnUiThread
                    }
                    if (!marker.delete()) return@runOnUiThread
                    when (path) {
                        PICK_BOOK_MARKER -> launchBookPicker()
                        EXIT_MARKER -> finish()
                        ORIENTATION_MARKER -> applyReaderOrientation()
                    }
                }
            }
        }.also { it.startWatching() }
    }

    @Suppress("DEPRECATION")
    private fun watchPomodoroRequests() {
        val root = File(filesDir, "data")
        if (!root.isDirectory && !root.mkdirs() && !root.isDirectory) return
        val markers = setOf(PomodoroFeedback.SCHEDULE, PomodoroFeedback.PREVIEW)
        fun consume(path: String) {
            if (isDestroyed) return
            val marker = File(root, path)
            if (marker.length() !in 2L..512L) return
            if (path == PomodoroFeedback.PREVIEW &&
                System.currentTimeMillis() - marker.lastModified() !in 0L..2_000L) {
                marker.delete()
                return
            }
            // Rename first so a fresh atomic request can't be deleted by this one.
            val claimed = File.createTempFile(".pulso-consumed-", ".json", root)
            try {
                if (marker.renameTo(claimed))
                    PomodoroFeedback.handle(applicationContext, path, JSONObject(claimed.readText()))
            } finally {
                claimed.delete()
            }
        }
        pomodoroObserver = object : FileObserver(root.absolutePath, FileObserver.MOVED_TO) {
            override fun onEvent(event: Int, path: String?) {
                if (path == null || path !in markers || (event and FileObserver.MOVED_TO) == 0) return
                runOnUiThread { runCatching { consume(path) } }
            }
        }.also { it.startWatching() }
        pomodoroDrain = {
            markers.forEach { path ->
                runCatching { consume(path) }.onFailure {
                    android.util.Log.w("PulsoPomodoro", "Cue request failed", it)
                }
            }
        }
        pomodoroDrain?.invoke()
    }

    override fun onDestroy() {
        pomodoroSweepHandler.removeCallbacks(pomodoroSweep)
        pomodoroDrain = null
        pomodoroObserver?.stopWatching()
        pomodoroObserver = null
        super.onDestroy()
    }

    private fun launchProtectedReading(marker: File) {
        val manager = getSystemService(KeyguardManager::class.java)
        val request = try {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O_MR1) {
                Toast.makeText(this, "La lectura con bloqueo requiere Android 8.1.", Toast.LENGTH_LONG).show()
                return
            }
            if (manager == null || !manager.isDeviceSecure || manager.isDeviceLocked || manager.isKeyguardLocked) {
                Toast.makeText(this, "Configura un PIN y desbloquea Android primero.", Toast.LENGTH_LONG).show()
                return
            }
            if (marker.length() !in 1L..(8L * 1024 * 1024)) return
            marker.readText(Charsets.UTF_8)
        } catch (_: Exception) {
            return
        } finally {
            marker.delete()
        }
        LockedReadingActivity.pending.set(request)
        try {
            startActivity(Intent(this, LockedReadingActivity::class.java))
        } catch (_: RuntimeException) {
            LockedReadingActivity.pending.set(null)
            Toast.makeText(this, "No se pudo preparar la lectura protegida.", Toast.LENGTH_LONG).show()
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

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putBoolean("pulsoBookPicker", pickerInFlight)
        super.onSaveInstanceState(outState)
    }

    @Suppress("DEPRECATION")
    private fun launchBookPicker() {
        if (pickerInFlight || !canReadDocuments()) return
        val request = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("application/pdf", "application/epub+zip"))
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        pickerInFlight = true
        try {
            startActivityForResult(request, PICK_BOOK_REQUEST)
        } catch (_: ActivityNotFoundException) {
            pickerInFlight = false
            Toast.makeText(this, "Android no encontró un selector de documentos.", Toast.LENGTH_SHORT).show()
        } catch (_: SecurityException) {
            pickerInFlight = false
            Toast.makeText(this, "No se pudo abrir el selector de documentos.", Toast.LENGTH_SHORT).show()
        }
    }

    @Suppress("DEPRECATION")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK_BOOK_REQUEST) return
        pickerInFlight = false
        if (resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        if (uri.scheme != "content" || !canReadDocuments()) return
        val extension = try {
            bookExtension(contentResolver.getType(uri))
        } catch (_: Exception) { null }
        if (extension == null) {
            Toast.makeText(this, "Elige un archivo PDF o EPUB.", Toast.LENGTH_SHORT).show()
            return
        }
        enqueueBook(uri, extension)
    }

    private fun canReadDocuments(): Boolean {
        val manager = getSystemService(KeyguardManager::class.java)
        return manager != null && !manager.isDeviceLocked && !manager.isKeyguardLocked
    }

    private fun bookExtension(type: String?): String? = when (type) {
        "application/pdf" -> "pdf"
        "application/epub+zip" -> "epub"
        else -> null
    }

    private fun receiveBook(intent: Intent?) {
        if (intent?.action != Intent.ACTION_VIEW || !canReadDocuments()) return
        val extension = bookExtension(intent.type) ?: return
        val uri = intent.data ?: return
        if (uri.scheme != "content") return
        enqueueBook(uri, extension)
    }

    private fun enqueueBook(uri: Uri, extension: String) {
        val fallbackName = "Documento." + extension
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

// Separate, non-exported window. Only the explicit allowlist can get here,
// and no file picker, library, links, settings or unlock requests exist here.
/** Same elapsed-realtime Pomodoro, transferred to the restricted reader. */
private class LockedPomodoro(data: JSONObject) {
    private val run = data.getString("run").also { require(it.matches(Regex("[a-f0-9]{32}"))) }
    private var revision = data.getInt("revision").also { require(it in 0..1000000) }
    private var origin = data.getLong("origin_ms").also { require(it in 0L..SystemClock.elapsedRealtime()) }
    private var pausedAt = if (data.isNull("paused_at_ms")) null
        else data.getLong("paused_at_ms").also { require(it in origin..SystemClock.elapsedRealtime()) }
    var resting = data.getBoolean("resting")
        private set
    private var inheritedWaiting = data.optBoolean("waiting")
    private val blocks = data.getInt("focus_blocks").coerceIn(2,8)
    private var completed = data.getInt("completed_blocks").coerceIn(0,blocks)
    private val focus = data.getInt("focus_minutes").coerceIn(1,60)
    private val short = data.getInt("break_minutes").coerceIn(1,30)
    private val long = data.getInt("long_break_minutes").coerceIn(1,60)
    private val sound = data.getBoolean("sound")
    private val duration get() = 60_000L * (if (!resting) focus else if (completed >= blocks) long else short)
    private val deadline get() = origin + duration
    val paused get() = pausedAt != null

    fun due(now: Long) = inheritedWaiting || (pausedAt ?: now) >= deadline
    fun fill(now: Long): Float {
        val portion = if (due(now)) 1f else ((pausedAt ?: now) - origin).toFloat().div(duration).coerceIn(0f,1f)
        return if (resting) portion else 1f-portion
    }

    fun schedule(context: Context) {
        if (inheritedWaiting) return
        val payload = if (paused) JSONObject() else JSONObject()
            .put("token", "$run-$revision").put("due", deadline)
            .put("cue", if (!resting) "lectura" else if (completed >= blocks) "sesion" else "descanso")
            .put("sound", sound)
        PomodoroFeedback.handle(context, PomodoroFeedback.SCHEDULE, payload)
    }

    fun touch(now: Long) {
        revision += 1
        val before = pausedAt
        when {
            before != null -> { origin += (now-before).coerceAtLeast(0L); pausedAt = null }
            due(now) -> {
                if (resting && completed >= blocks) completed = 0
                if (!resting) completed += 1
                resting = !resting
                inheritedWaiting = false
                origin = now
            }
            else -> pausedAt = now
        }
    }

    fun result() = JSONObject().put("run", run).put("revision", revision)
        .put("origin_ms", origin).put("paused_at_ms", pausedAt ?: JSONObject.NULL)
        .put("resting", resting).put("completed_blocks", completed)
        .put("waiting", due(SystemClock.elapsedRealtime()) && !paused)
}

class LockedReadingActivity : Activity() {
    companion object {
        internal val pending = AtomicReference<String?>(null)
    }
    private data class Book(val id: String, val title: String, val pages: List<List<String>>,
                            var index: Int, var row: Int)
    private val ui = Handler(Looper.getMainLooper())
    private val touched = mutableSetOf<String>()
    private var books = emptyList<Book>()
    private var selected = 0
    private var token = ""
    private var background = Color.rgb(16,24,32)
    private var ink = Color.rgb(237,244,246)
    private var fontSize = 17f
    private var opacity = 90
    private var textAlign = Paint.Align.CENTER
    private var guidePoints = 1
    private var markerColor = 0xffff5353.toInt()
    private var snap = true
    private var margin = 32
    private var padding = 20
    private var rowHeight = 32
    private var face = Typeface.MONOSPACE
    private var armedAt = 0L
    private var sawLocked = false
    private lateinit var manager: KeyguardManager
    private lateinit var welcome: TextView
    private lateinit var reader: ReadingSurface
    private var lockedDialog: AlertDialog? = null
    private var lastVisible: Boolean? = null
    private var lastPaintSecond = -1L
    private var lockedPomodoro: LockedPomodoro? = null
    private var pomodoroClaimed = false
    private var sessionMillis = 0L
    private var screenMillis = 0L
    private var screenContactSince: Long? = null
    private var screenEntryRow: Int? = null
    private var activeSince: Long? = null
    private var lastScreenSeconds = 0L
    private var lastScreenRate: Int? = null
    private val wordPattern = Regex("""[\p{L}\p{M}\p{N}_]+(?:[-’'][\p{L}\p{M}\p{N}_]+)*""")

    private fun liveMillis(now: Long) = activeSince?.let { (now-it).coerceAtLeast(0) } ?: 0L

    private fun readingActive(active: Boolean) {
        if (!active) screenContact(false)
        val now = SystemClock.elapsedRealtime()
        if (active && activeSince == null) activeSince = now
        if (!active && activeSince != null) {
            val change = liveMillis(now)
            sessionMillis += change
            activeSince = null
        }
    }

    private fun screenContact(active: Boolean, entryRow: Int? = null) {
        val now = SystemClock.elapsedRealtime()
        if (active && screenContactSince == null) {
            screenContactSince = now
            if (screenEntryRow == null) screenEntryRow = entryRow
        }
        if (!active) {
            screenContactSince?.let { screenMillis += (now-it).coerceAtLeast(0) }
            screenContactSince = null
        }
    }

    private fun leaveScreen(book: Book, forward: Boolean) {
        val now = SystemClock.elapsedRealtime()
        val delta = liveMillis(now)
        screenContact(false)
        val elapsed = screenMillis
        if (forward) {
            lastScreenSeconds = 0
            lastScreenRate = null
            val count = book.pages[book.index].drop(screenEntryRow ?: 0).sumOf { wordPattern.findAll(it).count() }
            if (elapsed >= 100 && count > 0) {
                lastScreenSeconds = elapsed / 1000
                lastScreenRate = kotlin.math.round(count * 60000.0 / elapsed).toInt()
            }
        }
        sessionMillis += delta
        screenMillis = 0
        screenEntryRow = null
        if (activeSince != null) activeSince = now
    }

    private val loop = object : Runnable {
        override fun run() {
            syncState()
            if (!isFinishing) ui.postDelayed(this, 200)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O_MR1 || savedInstanceState != null) {
            pending.set(null)
            finish()
            return
        }
        val lock = getSystemService(KeyguardManager::class.java)
        if (lock == null || !lock.isDeviceSecure || lock.isDeviceLocked || lock.isKeyguardLocked) {
            pending.set(null)
            finish()
            return
        }
        manager = lock
        val request = pending.getAndSet(null)
        if (request == null || !loadRequest(request)) {
            finish()
            return
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        armedAt = SystemClock.elapsedRealtime()
        render()
        setShowWhenLocked(true)
        syncState()
    }

    private fun loadRequest(raw: String): Boolean = try {
        val document = JSONObject(raw)
        lockedPomodoro = document.optJSONObject("pomodoro")?.let { runCatching { LockedPomodoro(it) }.getOrNull() }
        token = document.getString("token")
        require(token.matches(Regex("[a-f0-9]{32}")))
        val allowed = document.getJSONArray("books")
        require(allowed.length() in 1..5)
        val palette = document.getJSONArray("theme")
        background = Color.parseColor(palette.getString(0))
        ink = Color.parseColor(palette.getString(1))
        fontSize = document.getInt("font_size").coerceIn(12,32).toFloat()
        opacity = document.getInt("mask_opacity").coerceIn(90,100)
        markerColor = Color.parseColor(document.getString("marker"))
        guidePoints = if (document.optInt("guide_points", 1) == 2) 2 else 1
        textAlign = when (document.optString("text_align")) {
            "Izquierda" -> Paint.Align.LEFT
            "Derecha" -> Paint.Align.RIGHT
            else -> Paint.Align.CENTER
        }
        snap = document.getBoolean("snap")
        margin = document.getInt("margin").coerceIn(24,72)
        padding = document.getInt("padding").coerceIn(8,36)
        rowHeight = document.getInt("row_height").coerceIn(24,47)
        face = when (document.getString("font")) {
            "Serif" -> Typeface.SERIF
            "Sans serif" -> Typeface.SANS_SERIF
            else -> Typeface.MONOSPACE
        }
        books = List(allowed.length()) { i ->
            val row = allowed.getJSONObject(i)
            val id = row.getString("id")
            require(id.matches(Regex("[a-f0-9]{64}")))
            val pageList = row.getJSONArray("pages")
            require(pageList.length() in 1..20000)
            val pages = List(pageList.length()) { j ->
                val lines = pageList.getJSONArray(j)
                require(lines.length() <= 100)
                List(lines.length()) { k -> lines.getString(k) }
            }
            val page = row.getInt("index").coerceIn(pages.indices)
            Book(id, row.getString("title").take(85), pages, page,
                 row.getInt("line").coerceIn(0,(pages[page].size-1).coerceAtLeast(0)))
        }
        true
    } catch (_: Exception) { false }

    @Suppress("DEPRECATION")
    private fun render() {
        val root = android.widget.FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        setContentView(root)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            // Reserve cutout and navigation space even when the transient Android bars appear.
            root.setOnApplyWindowInsetsListener { view, insets ->
                val safe = insets.getInsetsIgnoringVisibility(
                    WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
                insets
            }
            window.insetsController?.let {
                it.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                it.hide(WindowInsets.Type.systemBars())
            }
        } else {
            window.decorView.systemUiVisibility =
                View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        }
        welcome = label(17).apply {
            text = "Modo Cacomixtle preparado. Pulsa encendido para bloquear y vuelve a encender la pantalla sin autenticarte."
            gravity = Gravity.CENTER
            setPadding(dp(24),dp(16),dp(24),dp(16))
        }
        reader = ReadingSurface()
        root.addView(reader, android.widget.FrameLayout.LayoutParams(-1,-1))
        root.addView(welcome, android.widget.FrameLayout.LayoutParams(-1,-1))
        reader.visibility = View.INVISIBLE
    }

    private fun canRead(): Boolean = ::manager.isInitialized && manager.isDeviceLocked && manager.isKeyguardLocked
    private fun hideBooks() {
        if (::reader.isInitialized) reader.visibility = View.INVISIBLE
    }
    private fun syncState() {
        if (!::reader.isInitialized || isFinishing) return
        val locked = canRead()
        if (!locked && (sawLocked || SystemClock.elapsedRealtime() - armedAt > 120_000)) {
            hideBooks()
            lockedDialog?.dismiss()
            end()
            return
        }
        if (locked) sawLocked = true
        if (locked && !pomodoroClaimed && lockedPomodoro != null) {
            pomodoroClaimed = true
            lockedPomodoro?.schedule(applicationContext)
        }
        if (locked && pomodoroClaimed) PomodoroFeedback.deliverIfDue(applicationContext)
        val visible = locked && (hasWindowFocus() || lockedDialog?.isShowing == true)
        readingActive(visible && lockedDialog?.isShowing != true && lockedPomodoro?.resting != true)
        if (visible != lastVisible) {
            lastVisible = visible
            reader.visibility = if (visible) View.VISIBLE else View.INVISIBLE
            welcome.visibility = if (locked) View.GONE else View.VISIBLE
        }
        val second = SystemClock.elapsedRealtime() / 1000
        if (visible && second != lastPaintSecond) {
            lastPaintSecond = second
            reader.invalidate()
        }
    }

    private fun readerMenu() {
        if (!canRead() || lockedDialog?.isShowing == true) return
        val ui = AlertDialog.Builder(this).setTitle("Modo Cacomixtle")
            .setPositiveButton("Volver al candado") { _, _ -> end() }
            .setNegativeButton("Seguir leyendo", null)
        if (books.size > 1) {
            ui.setSingleChoiceItems(books.map { it.title }.toTypedArray(), selected) { menu, index ->
                if (canRead() && index in books.indices) {
                    leaveScreen(books[selected], false)
                    selected = index
                    lastScreenSeconds = 0
                    lastScreenRate = null
                    reader.resetPoint()
                }
                menu.dismiss()
            }
        } else {
            ui.setMessage("Para desbloquear, vuelve al candado de Android.")
        }
        val dialog = ui.create()
        lockedDialog = dialog
        dialog.window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        dialog.setOnDismissListener {
            if (lockedDialog === dialog) lockedDialog = null
            syncState()
        }
        readingActive(false)
        dialog.show()
        dialog.getButton(AlertDialog.BUTTON_POSITIVE)?.setTextColor(Color.rgb(117,169,255))
    }

    private inner class ReadingSurface : View(this@LockedReadingActivity) {
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        private val hour = SimpleDateFormat("HH:mm", Locale.getDefault())
        private var activeGuide = -1
        private var pointerX = Float.NaN
        private var pointerY = Float.NaN
        private var guideTop = Float.NaN
        private var dragging = false
        private var pageCue = false
        private var lastLineCueMillis = -1L
        private var validDrag = false
        private var guideTouch = false
        private var tomatoTouch = false
        private var startY = 0f
        private var startRow = 0
        private val taps = GestureDetector(context, object : GestureDetector.SimpleOnGestureListener() {
            override fun onDown(e: MotionEvent): Boolean = true
            override fun onSingleTapConfirmed(e: MotionEvent): Boolean {
                if (!canRead() || isEdge(e)) return false
                movePage(if (e.x < width/2f) -1 else 1)
                return true
            }
            override fun onDoubleTap(e: MotionEvent): Boolean {
                if (!canRead() || isEdge(e)) return false
                readerMenu()
                return true
            }
        })

        private fun tomatoX() = width * .29f
        private fun tomatoY() = bottom() + dp(12)
        private fun tomatoHit(e: MotionEvent) = lockedPomodoro != null && pomodoroClaimed &&
            e.y >= bottom() && kotlin.math.abs(e.y-tomatoY()) <= dp(13) &&
            kotlin.math.abs(e.x-tomatoX()) <= dp(13)

        private fun drawTomato(canvas: Canvas) {
            val timer = lockedPomodoro ?: return
            if (!pomodoroClaimed) return
            val now = SystemClock.elapsedRealtime()
            val x = tomatoX()
            val y = tomatoY()
            val bit = dp(1).coerceAtLeast(1).toFloat()
            val rows = listOf(3 to 8, 2 to 10, 1 to 12, 0 to 14, 0 to 14, 0 to 14, 1 to 12, 2 to 10, 3 to 8)
            val start = y - 4 * bit
            val filled = timer.fill(now)
            for ((index, row) in rows.withIndex()) {
                val left = x + (row.first - 7) * bit
                val top = start + index * bit
                val right = left + row.second * bit
                paint.color = 0xff6a4d4c.toInt()
                canvas.drawRect(left, top, right, top + bit, paint)
                val full = filled > 0 && index + 1 >= rows.size * (1 - filled)
                paint.color = if (!full) 0xff281b1c.toInt()
                    else if (timer.resting) 0xff8ac47b.toInt() else 0xfff07870.toInt()
                canvas.drawRect(left + bit, top, right - bit, top + bit, paint)
            }
            paint.color = 0xff8ac47b.toInt()
            canvas.drawRect(x - bit, start - 3 * bit, x + bit, start, paint)
            if (timer.paused || timer.due(now)) {
                paint.color = Color.WHITE
                canvas.drawRect(x - bit, y - bit, x + bit, y + bit, paint)
            }
        }

        private fun top() = dp(28).toFloat()
        private fun bottom() = height - dp(margin).toFloat()
        private fun lineHeight(count: Int) = minOf(dp(rowHeight).toFloat(),
            ((bottom() - top() - dp(18)) / count.coerceAtLeast(1)).coerceAtLeast(1f))
        private fun isEdge(event: MotionEvent) = event.y >= bottom() ||
            (width > 2 * dp(32) && (event.x < dp(32) || event.x >= width - dp(32)))

        fun pageHaptic() {
            if (!canRead()) return
            // Android's haptic preference still applies; do not override it.
            performHapticFeedback(HapticFeedbackConstants.CONTEXT_CLICK)
        }

        private fun lineHaptic() {
            val now = SystemClock.elapsedRealtime()
            if (lastLineCueMillis < 0 || now - lastLineCueMillis >= 45) {
                performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
                lastLineCueMillis = now
            }
        }

        private fun anchors(): FloatArray {
            if (guidePoints != 2 || width < dp(144)) return floatArrayOf(width / 2f)
            val inset = maxOf(dp(48).toFloat(), width * .20f)
            return floatArrayOf(inset, width - inset)
        }

        fun resetPoint() {
            activeGuide = -1
            pointerX = Float.NaN
            pointerY = Float.NaN
            guideTop = Float.NaN
            invalidate()
        }

        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            canvas.drawColor(Color.BLACK)
            if (!canRead()) return
            val book = books[selected]
            val lines = book.pages[book.index]
            val row = lineHeight(lines.size)
            paint.color = this@LockedReadingActivity.background
            canvas.drawRect(0f,0f,width.toFloat(),bottom(),paint)
            paint.color = ink
            paint.typeface = face
            paint.textAlign = textAlign
            val side = dp(padding).toFloat()
            val textX = when (textAlign) {
                Paint.Align.LEFT -> side
                Paint.Align.RIGHT -> width - side
                else -> width / 2f
            }
            val preferredSize = dp(fontSize.toInt()).toFloat().coerceAtMost(row * .78f)
            for ((i,line) in lines.withIndex()) {
                paint.textSize = preferredSize
                val measured = paint.measureText(line)
                val available = (width - 2*side).coerceAtLeast(1f)
                if (measured > available) paint.textSize *= available / measured
                val baseline = top() + row * (i + .5f) - (paint.ascent() + paint.descent()) / 2f
                canvas.drawText(line,textX,baseline,paint)
            }
            val aperture = if (guideTop.isNaN()) top() + book.row * row else guideTop
            paint.color = Color.argb((opacity / 100f * 255).toInt(),0,0,0)
            canvas.drawRect(0f,0f,width.toFloat(),aperture,paint)
            canvas.drawRect(0f,aperture+row,width.toFloat(),bottom(),paint)
            paint.color = markerColor
            val pointY = if (pointerY.isNaN()) aperture+row+dp(12) else pointerY.coerceIn(0f,bottom())
            for ((i, anchor) in anchors().withIndex()) {
                val x = if (i == activeGuide && !pointerX.isNaN()) pointerX.coerceIn(0f,width.toFloat()) else anchor
                canvas.drawCircle(x, pointY, dp(9).toFloat(), paint)
            }
            paint.color = 0xffa3adb5.toInt()
            paint.typeface = Typeface.MONOSPACE
            paint.textSize = dp(11).toFloat()
            val y = bottom() + dp(12) - (paint.ascent() + paint.descent()) / 2f
            paint.textAlign = Paint.Align.LEFT
            canvas.drawText(hour.format(Date()),dp(10).toFloat(),y,paint)
            val elapsed = (sessionMillis + liveMillis(SystemClock.elapsedRealtime())) / 1000
            paint.textAlign = Paint.Align.CENTER
            canvas.drawText(String.format(Locale.ROOT,"%02d:%02d:%02d",elapsed/3600,elapsed/60%60,elapsed%60),width/2f,y,paint)
            paint.textAlign = Paint.Align.RIGHT
            canvas.drawText("Pant. ${book.index+1}/${book.pages.size}",width-dp(10).toFloat(),y-dp(5),paint)
            paint.textSize = dp(9).toFloat()
            val pace = String.format(Locale.ROOT,"%d:%02d · %s ppm",lastScreenSeconds/60,
                lastScreenSeconds%60,lastScreenRate?.toString() ?: "—")
            val w = paint.measureText(pace)
            val available = width/2f - dp(45)
            if (w > available && available > 0) paint.textSize *= available/w
            canvas.drawText(pace,width-dp(10).toFloat(),y+dp(6),paint)
            drawTomato(canvas)
        }

        override fun performClick(): Boolean = super.performClick()

        override fun onTouchEvent(event: MotionEvent): Boolean {
            if (event.actionMasked == MotionEvent.ACTION_UP || event.actionMasked == MotionEvent.ACTION_CANCEL) {
                screenContact(false)
            }
            if (!canRead()) {
                screenContact(false)
                return false
            }
            val action = event.actionMasked
            if (tomatoTouch && action != MotionEvent.ACTION_DOWN) {
                if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                    tomatoTouch = false
                    if (action == MotionEvent.ACTION_UP && tomatoHit(event) && lockedDialog?.isShowing != true) {
                        lockedPomodoro?.let {
                            it.touch(SystemClock.elapsedRealtime())
                            it.schedule(applicationContext)
                        }
                        readingActive(hasWindowFocus() && lockedPomodoro?.resting != true)
                        savePositions()
                        invalidate()
                        performClick()
                    }
                }
                return true
            }
            val book = books[selected]
            val lines = book.pages[book.index]
            val row = lineHeight(lines.size)
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    dragging = false
                    pageCue = false
                    startY = event.y
                    startRow = book.row
                    val aperture = if (guideTop.isNaN()) top()+book.row*row else guideTop
                    val positions = anchors()
                    activeGuide = positions.indices.minByOrNull { kotlin.math.abs(positions[it] - event.x) } ?: 0
                    val x = positions[activeGuide]
                    val y = if (pointerY.isNaN()) aperture+row+dp(12) else pointerY.coerceIn(0f,bottom())
                    val dx = event.x-x
                    val dy = event.y-y
                    val sideEdge = width > 2 * dp(32) && (event.x < dp(32) || event.x >= width - dp(32))
                    guideTouch = !sideEdge && lines.isNotEmpty() &&
                        lockedDialog?.isShowing != true && dx*dx+dy*dy <= dp(22)*dp(22)
                    tomatoTouch = !guideTouch && tomatoHit(event) && lockedDialog?.isShowing != true
                    if (tomatoTouch) {
                        screenContact(false)
                        return true
                    }
                    validDrag = guideTouch || !isEdge(event)
                    screenContact(guideTouch && lockedPomodoro?.resting != true, book.row)
                }
                MotionEvent.ACTION_MOVE -> if (validDrag && lines.isNotEmpty() &&
                    (dragging || kotlin.math.abs(event.y - startY) >= dp(7))) {
                    dragging = true
                    val clearance = if (snap) (row - dp(12)).coerceIn(dp(8).toFloat(),dp(20).toFloat()) else dp(20).toFloat()
                    val a = (event.y - clearance - row).coerceIn(top(),top()+row*(lines.size-1))
                    val nextRow = ((a-top())/row).toInt().coerceIn(lines.indices)
                    val atPageEnd = event.y >= bottom() && book.index < book.pages.lastIndex
                    if (atPageEnd && !pageCue) {
                        pageHaptic()
                        pageCue = true
                    } else if (!atPageEnd && nextRow != book.row) {
                        lineHaptic()
                    }
                    if (!atPageEnd) pageCue = false
                    book.row = nextRow
                    guideTop = if (snap) top()+book.row*row else a
                    pointerX = event.x
                    pointerY = event.y + dp(12)
                    invalidate()
                }
                MotionEvent.ACTION_UP -> if (dragging) {
                    if (event.y >= bottom() && book.index < book.pages.lastIndex) movePage(1, haptic = !pageCue)
                    else {
                        activeGuide = -1
                        pointerX = Float.NaN
                        remember(book)
                        invalidate()
                    }
                    dragging = false
                }
                MotionEvent.ACTION_CANCEL -> if (dragging) {
                    book.row = startRow
                    dragging = false
                    resetPoint()
                }
            }
            if (!guideTouch) taps.onTouchEvent(event)
            return true
        }
    }

    private fun remember(book: Book) { touched.add(book.id) }

    private fun anchor(book: Book): Int {
        var units = 0
        // Python's persistent anchor counts unicode code points, not UTF-16 units.
        for (index in 0..book.index) {
            val page = book.pages[index]
            for (row in page.indices) {
                if (index == book.index && row >= book.row) break
                units += page[row].codePoints().filter { !Character.isWhitespace(it) && !Character.isSpaceChar(it) }.count().toInt()
            }
        }
        return units
    }

    private fun movePage(step: Int, haptic: Boolean = true) {
        if (!canRead()) return
        val book = books[selected]
        val target = (book.index + step).coerceIn(book.pages.indices)
        if (target == book.index) return
        if (haptic) reader.pageHaptic()
        leaveScreen(book, step > 0)
        book.index = target
        book.row = 0
        remember(book)
        reader.resetPoint()
    }

    private fun savePositions() {
        if (touched.isEmpty() && !pomodoroClaimed) return
        val positions = JSONObject()
        books.filter { it.id in touched }.forEach { positions.put(it.id, anchor(it)) }
        val root = File(filesDir, "data")
        val temp = File(root, ".pulso-lock-result.tmp")
        try {
            val result = JSONObject().put("token", token).put("positions", positions)
            if (pomodoroClaimed) lockedPomodoro?.let { result.put("pomodoro", it.result()) }
            temp.writeText(result.toString(), Charsets.UTF_8)
            temp.renameTo(File(root, ".pulso-lock-result"))
        } catch (_: Exception) { } finally { temp.delete() }
    }

    private fun end() {
        savePositions()
        if (pomodoroClaimed) PomodoroFeedback.suspendForHandoff(applicationContext)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) setShowWhenLocked(false)
        finish()
    }

    override fun onResume() {
        super.onResume()
        ui.removeCallbacks(loop)
        if (::reader.isInitialized) loop.run()
    }
    override fun onPause() {
        ui.removeCallbacks(loop)
        readingActive(false)
        if (::reader.isInitialized) {
            hideBooks()
            lockedDialog?.dismiss()
            lastVisible = null
            savePositions()
        }
        super.onPause()
    }
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        syncState()
    }
    @Suppress("DEPRECATION")
    override fun onBackPressed() { end() }

    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
    private fun label(size: Int) = TextView(this).apply {
        textSize = size.toFloat()
        setTextColor(0xffe6f3f3.toInt())
        gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(6), 0, dp(6), 0)
    }
}
