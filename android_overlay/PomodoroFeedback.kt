package {{ cookiecutter.org_name_2 }}.{{ cookiecutter.package_name }}

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.os.VibrationEffect
import android.os.Vibrator
import android.provider.Settings
import org.json.JSONObject
import java.io.File

/** One native alarm per active phase; the UI, not the alarm, advances the phase. */
class PomodoroAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (!PomodoroFeedback.deliver(context, intent.getStringExtra("token"))) return
        // Keep a process launched by the alarm alive for the short cue.
        val pending = goAsync()
        Handler(Looper.getMainLooper()).postDelayed({ pending.finish() }, 7_000)
    }
}

@Suppress("DEPRECATION")
internal object PomodoroFeedback {
    const val SCHEDULE = ".pulso-pomodoro-schedule"
    const val PREVIEW = ".pulso-pomodoro-preview"
    private val handler = Handler(Looper.getMainLooper())
    private var callback: Runnable? = null
    private var player: MediaPlayer? = null
    private var vibrating = false
    private val assets = mapOf("lectura" to R.raw.pulso_fin_lectura,
        "descanso" to R.raw.pulso_fin_descanso, "sesion" to R.raw.pulso_fin_sesion)

    private fun prefs(context: Context) =
        context.getSharedPreferences("pulso-pomodoro-alarm", Context.MODE_PRIVATE)

    private fun intent(context: Context, token: String? = null) =
        Intent(context, PomodoroAlarmReceiver::class.java).putExtra("token", token)

    private fun pending(context: Context, token: String? = null) =
        PendingIntent.getBroadcast(context, 0x506d, intent(context, token),
            (if (token == null) PendingIntent.FLAG_NO_CREATE else PendingIntent.FLAG_UPDATE_CURRENT) or
                PendingIntent.FLAG_IMMUTABLE)

    fun handle(context: Context, path: String, payload: JSONObject) {
        if (path == PREVIEW) {
            assets[payload.optString("cue")]?.let { playSound(context, it) }
            return
        }
        val token = payload.optString("token")
        val store = prefs(context)
        val alarm = context.getSystemService(AlarmManager::class.java)
        if (token.isBlank()) {
            clearCallback()
            pending(context)?.let { alarm?.cancel(it); it.cancel() }
            store.edit().clear().commit()
            stop(context)
            return
        }
        val cue = payload.optString("cue")
        val now = SystemClock.elapsedRealtime()
        val due = if (payload.optBoolean("fire")) now else payload.optLong("due", -1L)
        if (cue !in assets || due <= 0 || due > now + 3_601_000L) return
        val same = token == store.getString("token", null)
        if (same && store.getBoolean("delivered", false)) return
        if (!same) stop(context)
        store.edit().putString("token", token)
            .putString("cue", cue).putLong("due", due)
            .putBoolean("sound", payload.optBoolean("sound"))
            .putBoolean("delivered", false).commit()
        refreshHandler(context)
        // System backup can be delayed by Android's idle policy. It does not
        // require exact-alarm access and must not prevent foreground feedback.
        runCatching {
            pending(context, token)?.let {
                alarm?.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, maxOf(now, due), it)
            }
        }
    }

    // A Handler delay excludes deep sleep. Rebind it to elapsed realtime
    // when the user returns, to deliver any pending cue at most once.
    fun refreshHandler(context: Context) {
        clearCallback()
        val store = prefs(context)
        val token = store.getString("token", null) ?: return
        if (store.getBoolean("delivered", false)) return
        val due = store.getLong("due", 0L)
        if (due <= 0) return
        val app = context.applicationContext
        callback = Runnable { deliver(app, token) }.also {
            handler.postDelayed(it, maxOf(0, due - SystemClock.elapsedRealtime()))
        }
    }

    fun suspendForHandoff(context: Context) {
        clearCallback()
        val alarm = context.getSystemService(AlarmManager::class.java)
        pending(context)?.let { alarm?.cancel(it); it.cancel() }
        stop(context)
    }

    fun deliverIfDue(context: Context) {
        deliver(context, prefs(context).getString("token", null))
    }

    private fun clearCallback() {
        callback?.let(handler::removeCallbacks)
        callback = null
    }

    fun deliver(context: Context, token: String?): Boolean {
        val store = prefs(context)
        if (token.isNullOrBlank() || token != store.getString("token", null) ||
            store.getBoolean("delivered", false) || SystemClock.elapsedRealtime() < store.getLong("due", 0L))
            return false
        val asset = assets[store.getString("cue", null)] ?: return false
        store.edit().putBoolean("delivered", true).commit()
        // Leave the backup alarm armed if this is the foreground handler:
        // its receiver rechecks the token and cannot play the cue twice.
        stop(context)
        val vibrator = context.getSystemService(Vibrator::class.java)
        val pattern = longArrayOf(0, 180, 1020, 180, 1020, 180, 1020, 180, 1020, 180, 1020, 180)
        try {
            if (Settings.System.getInt(context.contentResolver, Settings.System.HAPTIC_FEEDBACK_ENABLED, 1) != 0 &&
                vibrator?.hasVibrator() == true) {
                val attribution = alarmAttributes()
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                    vibrator.vibrate(VibrationEffect.createWaveform(pattern, -1), attribution)
                else
                    vibrator.vibrate(pattern, -1, attribution)
                vibrating = true
            }
        } catch (_: RuntimeException) { /* Optional feedback only. */ }
        val soundStarted = store.getBoolean("sound", false) && playSound(context, asset)
        acknowledge(context, token, vibrating, soundStarted)
        return true
    }

    private fun acknowledge(context: Context, token: String, vibration: Boolean, sound: Boolean) {
        runCatching {
            val root = File(context.filesDir, "data")
            val tmp = File(root, ".pulso-pomodoro-delivery.tmp")
            tmp.writeText(JSONObject().put("token", token)
                .put("vibration_started", vibration).put("sound_started", sound).toString())
            tmp.renameTo(File(root, ".pulso-pomodoro-delivery"))
        }
    }

    private fun alarmAttributes() = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_ALARM)
        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
        .build()

    private fun playSound(context: Context, asset: Int): Boolean {
        player?.release()
        player = null
        val audio = runCatching { MediaPlayer.create(context, asset, alarmAttributes(), 0) }
            .getOrNull() ?: return false
        player = audio
        fun release() {
            if (player === audio) {
                player = null
                audio.release()
            }
        }
        audio.setOnCompletionListener { release() }
        audio.setOnErrorListener { _, _, _ -> release(); true }
        try {
            audio.start()
            handler.postDelayed({ release() }, 7_000)
            return true
        } catch (_: RuntimeException) {
            release()
            return false
        }
    }

    private fun stop(context: Context) {
        player?.release()
        player = null
        if (vibrating) {
            runCatching { context.getSystemService(Vibrator::class.java)?.cancel() }
            vibrating = false
        }
    }
}
