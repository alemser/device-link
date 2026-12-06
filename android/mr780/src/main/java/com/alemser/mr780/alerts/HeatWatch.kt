package com.alemser.mr780.alerts

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.content.edit
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.alemser.mr780.MainActivity
import com.alemser.mr780.R
import com.alemser.mr780.amp.Heat
import com.alemser.mr780.amp.OwnRoutes
import com.alemser.mr780.amp.alert
import com.alemser.mr780.amp.heat
import java.io.IOException
import java.util.Locale
import java.util.concurrent.TimeUnit

/**
 * The heat alerts with the app closed: every quarter of an hour (Android's shortest period for background work) one
 * GET /state and one GET /settings, no stream held open (docs/contract-v2.md, "For the app"). A notification goes out
 * when the amp crosses a limit on the way up, once per limit; back under the warning, the next rise tells again.
 * With the app open the panel shows the heat live, so this is for the evening the phone is in a pocket.
 */
class HeatWatch(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val host = prefs.getString(HOST, null) ?: return Result.success()
        val routes = OwnRoutes(host)
        val (temperature, limits) = try {
            routes.state().temperatureC to routes.settings().temperature
        } catch (_: IOException) {
            return Result.success()         // the amp unplugged, the phone away: nothing to say
        }
        val told = Heat.entries.getOrElse(prefs.getInt(TOLD, Heat.NORMAL.ordinal)) { Heat.NORMAL }
        val now = heat(temperature, limits)
        val (tell, remember) = alert(now, told)
        prefs.edit { putInt(TOLD, remember.ordinal) }
        if (tell && temperature != null) notify(applicationContext, now, temperature)
        return Result.success()
    }

    companion object {
        private const val WORK = "heat-watch"
        private const val PREFS = "mr780"
        private const val HOST = "host"
        private const val TOLD = "heat_told"
        private const val CHANNEL = "heat"
        private const val NOTE = 780

        /** Starts or stops the watch; kept across restarts of the phone by WorkManager itself. */
        fun watch(context: Context, on: Boolean) {
            val work = WorkManager.getInstance(context)
            if (!on) {
                work.cancelUniqueWork(WORK)
                return
            }
            val request = PeriodicWorkRequestBuilder<HeatWatch>(15, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.UNMETERED).build())
                .build()
            work.enqueueUniquePeriodicWork(WORK, ExistingPeriodicWorkPolicy.UPDATE, request)
        }

        fun canNotify(context: Context) = Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

        fun notify(context: Context, level: Heat, temperatureC: Double) {
            if (!canNotify(context)) return
            val manager = context.getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(
                NotificationChannel(CHANNEL, "The amp's heat", NotificationManager.IMPORTANCE_HIGH)
                    .apply { description = "When the MR 780 runs warmer than its limits" },
            )
            val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val reading = String.format(Locale.US, "%.1f °C inside the amp", temperatureC)
            val note = NotificationCompat.Builder(context, CHANNEL)
                .setSmallIcon(R.drawable.ic_heat)
                .setColor(if (level == Heat.HOT) 0xFFFF453A.toInt() else 0xFFFFB347.toInt())
                .setContentTitle(if (level == Heat.HOT) "MR 780 is too hot" else "MR 780 is running warm")
                .setContentText(if (level == Heat.HOT) "$reading. Give it air, or let it rest in standby." else "$reading.")
                .setContentIntent(open)
                .setAutoCancel(true)
                .build()
            try {
                NotificationManagerCompat.from(context).notify(NOTE, note)
            } catch (_: SecurityException) {
                // The permission was taken back between the check and now.
            }
        }
    }
}
