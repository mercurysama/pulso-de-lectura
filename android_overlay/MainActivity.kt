package {{ cookiecutter.org_name_2 }}.{{ cookiecutter.package_name }}

import android.app.Activity
import android.app.KeyguardManager
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.MotionEvent
import android.view.WindowManager
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.AdapterView
import android.widget.TextView
import java.util.concurrent.atomic.AtomicReference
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
        private const val LOCK_MARKER = ".pulso-lock-request"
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
        val markers = setOf(EXIT_MARKER, SOFT_TONE_MARKER, DOUBLE_TONE_MARKER, LOCK_MARKER)
        // Discard requests left over from a process that stopped watching.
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
                    if (path == EXIT_MARKER) finish() else playPomodoroTone(path == DOUBLE_TONE_MARKER)
                }
            }
        }.also { it.startWatching() }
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
        val manager = getSystemService(KeyguardManager::class.java)
        if (manager == null || manager.isDeviceLocked || manager.isKeyguardLocked) return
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

// Separate, non-exported window. Only the explicit allowlist can get here,
// and no file picker, library, links, settings or unlock requests exist here.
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
    private var dim = 0.10f
    private var face = Typeface.MONOSPACE
    private var armedAt = 0L
    private var sawLocked = false
    private lateinit var manager: KeyguardManager
    private lateinit var status: TextView
    private lateinit var pageLabel: TextView
    private lateinit var pageArea: LinearLayout
    private lateinit var selector: Spinner
    private lateinit var buttons: LinearLayout
    private var rows = emptyList<TextView>()
    private var lastVisible: Boolean? = null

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
        token = document.getString("token")
        require(token.matches(Regex("[a-f0-9]{32}")))
        val allowed = document.getJSONArray("books")
        require(allowed.length() in 1..5)
        val palette = document.getJSONArray("theme")
        background = Color.parseColor(palette.getString(0))
        ink = Color.parseColor(palette.getString(1))
        fontSize = document.getInt("font_size").coerceIn(12,32).toFloat()
        dim = (1f - document.getInt("mask_opacity").coerceIn(90,100) / 100f)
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

    private fun render() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14),dp(10),dp(14),dp(8))
            setBackgroundColor(0xff101820.toInt())
        }
        setContentView(root)
        status = label(15)
        root.addView(status)
        selector = Spinner(this)
        root.addView(selector)
        selector.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item,
            books.map { it.title })
        selector.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                if (!canRead() || position !in books.indices || selected == position) return
                selected = position
                drawPage()
            }
        }
        pageArea = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(pageArea, LinearLayout.LayoutParams(-1, 0, 1f))
        pageArea.setOnTouchListener { v, event ->
            if (!canRead()) return@setOnTouchListener false
            val book = books[selected]
            if (event.actionMasked == MotionEvent.ACTION_DOWN || event.actionMasked == MotionEvent.ACTION_MOVE) {
                if (rows.isNotEmpty()) {
                    val lineHeight = v.height.toFloat() / rows.size
                    if (lineHeight > 0f) {
                        val index = ((event.y - dp(12)) / lineHeight).toInt().coerceIn(rows.indices)
                        if (index != book.row) {
                            book.row = index
                            remember(book)
                            highlight()
                        }
                    }
                }
            } else if (event.actionMasked == MotionEvent.ACTION_UP) v.performClick()
            true
        }
        pageLabel = label(12)
        root.addView(pageLabel)
        buttons = LinearLayout(this)
        root.addView(buttons)
        for ((title, action) in listOf<Pair<String, () -> Unit>>(
            "Anterior" to { movePage(-1) }, "Siguiente" to { movePage(1) })) {
            buttons.addView(Button(this).apply {
                text = title
                isAllCaps = false
                setOnClickListener { action() }
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }
        root.addView(Button(this).apply {
            text = "Volver al candado"
            isAllCaps = false
            backgroundTintList = android.content.res.ColorStateList.valueOf(Color.rgb(39,88,152))
            setTextColor(Color.WHITE)
            contentDescription = "Volver al candado. Desbloquea desde la pantalla de Android."
            setOnClickListener { end() }
        })
        root.addView(label(12).apply {
            text = "Para desbloquear, vuelve al candado de Android."
            gravity = Gravity.CENTER
        })
        hideBooks()
    }

    private fun canRead(): Boolean = ::manager.isInitialized && manager.isDeviceLocked && manager.isKeyguardLocked
    private fun hideBooks() {
        selector.visibility = View.GONE
        pageLabel.visibility = View.GONE
        pageArea.visibility = View.INVISIBLE
        buttons.visibility = View.GONE
    }
    private fun syncState() {
        if (!::status.isInitialized || isFinishing) return
        val locked = canRead()
        if (!locked && (sawLocked || SystemClock.elapsedRealtime() - armedAt > 120_000)) {
            hideBooks()
            end()
            return
        }
        val visible = locked && hasWindowFocus()
        if (locked) sawLocked = true
        if (visible == lastVisible) return
        lastVisible = visible
        if (visible) {
            status.text = "Modo Cacomixtle · Android bloqueado"
            selector.visibility = if (books.size > 1) View.VISIBLE else View.GONE
            pageLabel.visibility = View.VISIBLE
            pageArea.visibility = View.VISIBLE
            buttons.visibility = View.VISIBLE
            drawPage()
        } else {
            status.text = if (locked) "Android bloqueado" else
                "Modo Cacomixtle preparado. Pulsa encendido para bloquear y vuelve a encender la pantalla sin autenticarte."
            hideBooks()
        }
    }

    private fun drawPage() {
        if (!canRead()) return
        val book = books[selected]
        pageArea.removeAllViews()
        rows = book.pages[book.index].map { line ->
            label(fontSize.toInt()).apply {
                text = line
                typeface = face
                maxLines = 1
                setSingleLine(true)
                setHorizontallyScrolling(false)
                setAutoSizeTextTypeUniformWithConfiguration(8,fontSize.toInt(),1,android.util.TypedValue.COMPLEX_UNIT_SP)
            }.also { pageArea.addView(it, LinearLayout.LayoutParams(-1,0,1f)) }
        }
        pageLabel.text = "Pantalla ${book.index+1}/${book.pages.size}"
        highlight()
    }

    private fun highlight() {
        val book = books[selected]
        rows.forEachIndexed { i, view ->
            val active = i == book.row
            view.setBackgroundColor(if (active) background else Color.BLACK)
            view.setTextColor(if (active) ink else Color.argb((dim*255).toInt(),
                Color.red(ink), Color.green(ink), Color.blue(ink)))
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

    private fun movePage(step: Int) {
        if (!canRead()) return
        val book = books[selected]
        val target = (book.index + step).coerceIn(book.pages.indices)
        if (target == book.index) return
        book.index = target
        book.row = 0
        remember(book)
        drawPage()
    }

    private fun savePositions() {
        if (touched.isEmpty()) return
        val positions = JSONObject()
        books.filter { it.id in touched }.forEach { positions.put(it.id, anchor(it)) }
        val root = File(filesDir, "data")
        val temp = File(root, ".pulso-lock-result.tmp")
        try {
            temp.writeText(JSONObject().put("token", token).put("positions", positions).toString(), Charsets.UTF_8)
            temp.renameTo(File(root, ".pulso-lock-result"))
        } catch (_: Exception) { } finally { temp.delete() }
    }

    private fun end() {
        savePositions()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) setShowWhenLocked(false)
        finish()
    }

    override fun onResume() {
        super.onResume()
        ui.removeCallbacks(loop)
        if (::status.isInitialized) loop.run()
    }
    override fun onPause() {
        ui.removeCallbacks(loop)
        if (::status.isInitialized) {
            hideBooks()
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
