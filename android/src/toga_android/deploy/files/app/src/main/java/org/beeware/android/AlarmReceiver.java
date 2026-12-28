package org.beeware.android;

import android.annotation.SuppressLint;
import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.util.Log;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;

import com.chaquo.python.Python;

/**
 * Delivers alarms scheduled with Toga's alarms API.
 *
 * AlarmManager calls this receiver when an alarm comes due. It posts the alarm's
 * notification without starting Python and, if the app is running, tells the app
 * that the alarm has come due.
 *
 * Notification levels are the names of Toga's NotificationLevel values: PASSIVE,
 * NORMAL, TIME_SENSITIVE and ALARM. An ALARM notification that AlarmRinger shows uses
 * RINGING instead, because AlarmRinger makes the sound.
 */
public class AlarmReceiver extends BroadcastReceiver {
    private static final String TAG = "AlarmReceiver";

    // The intent extra that carries an alarm's ID to MainActivity when its
    // notification is tapped. Toga's Android backend uses the same name.
    public static final String ALARM_ID = "org.beeware.android.ALARM_ID";

    // Whether the user opened MainActivity by tapping the notification of an alarm
    // that's ringing. Toga's Android backend uses the same name.
    public static final String ANSWERED = "org.beeware.android.ANSWERED";

    static final String RINGING = "RINGING";

    static final String EXTRA_ID = "id";
    static final String EXTRA_TITLE = "title";
    static final String EXTRA_BODY = "body";
    private static final String EXTRA_LEVEL = "level";

    @Override
    public void onReceive(Context context, Intent intent) {
        String id = intent.getStringExtra(EXTRA_ID);
        String title = intent.getStringExtra(EXTRA_TITLE);
        if (title != null) {
            String body = intent.getStringExtra(EXTRA_BODY);
            String level = intent.getStringExtra(EXTRA_LEVEL);
            if (
                !"ALARM".equals(level)
                || !AlarmRinger.start(context, id, title, body)
            ) {
                postNotification(context, id, title, body, level);
            }
        }

        // If the app is running, deliver the alarm now. Toga's own timer stops while
        // the device is asleep, and only AlarmManager wakes it. MainActivity starts
        // Python, so Python is running whenever MainActivity exists.
        MainActivity activity = MainActivity.singletonThis;
        if (activity != null && !activity.isDestroyed()) {
            Python.getInstance()
                .getModule("toga_android.services.alarms")
                .callAttr("alarm_fired", id);
        }
    }

    /**
     * Register an alarm with AlarmManager, replacing any alarm with the same ID.
     *
     * @param time The time the alarm comes due, in milliseconds since the epoch.
     * @param title The notification's title, or null for an alarm without one.
     * @param body The notification's text, or null.
     * @param level The notification's level, or null.
     */
    public static void schedule(
        Context context, String id, long time, String title, String body, String level
    ) {
        Intent intent = alarmIntent(context, id);
        intent.putExtra(EXTRA_ID, id);
        if (title != null) {
            intent.putExtra(EXTRA_TITLE, title);
            intent.putExtra(EXTRA_BODY, body);
            intent.putExtra(EXTRA_LEVEL, level);
        }
        PendingIntent pending = PendingIntent.getBroadcast(
            context,
            0,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        AlarmManager manager = context.getSystemService(AlarmManager.class);
        if (!canScheduleExactAlarms(context)) {
            // Without exact-alarm access, Doze can delay the alarm by several minutes.
            manager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, time, pending);
        } else if ("ALARM".equals(level)) {
            PendingIntent show = PendingIntent.getActivity(
                context,
                0,
                new Intent(context, MainActivity.class),
                PendingIntent.FLAG_IMMUTABLE
            );
            manager.setAlarmClock(new AlarmManager.AlarmClockInfo(time, show), pending);
        } else {
            manager.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, time, pending);
        }
    }

    /** Remove an alarm from AlarmManager. An unknown ID does nothing. */
    public static void cancel(Context context, String id) {
        PendingIntent pending = PendingIntent.getBroadcast(
            context,
            0,
            alarmIntent(context, id),
            PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE
        );
        if (pending != null) {
            context.getSystemService(AlarmManager.class).cancel(pending);
            pending.cancel();
        }
    }

    /** The user has opened the app by tapping the notification of a ringing alarm. */
    public static void answer(Context context, String id) {
        context.startService(AlarmRinger.answerIntent(context, id));
    }

    /** Stop any alarms that are ringing, and remove their notifications. */
    public static void stopRinging(Context context) {
        AlarmRinger.stop(context);
    }

    static boolean canScheduleExactAlarms(Context context) {
        return Build.VERSION.SDK_INT < 31
            || context.getSystemService(AlarmManager.class).canScheduleExactAlarms();
    }

    /** Whether the app has the permissions an ALARM notification needs. */
    static boolean canShowAlarms(Context context) {
        return canScheduleExactAlarms(context)
            && (
                Build.VERSION.SDK_INT < 34
                || context.getSystemService(NotificationManager.class)
                    .canUseFullScreenIntent()
            );
    }

    /** Post an alarm's notification. */
    static void postNotification(
        Context context, String id, String title, String body, String level
    ) {
        post(context, id, notification(context, id, title, body, level));
    }

    /**
     * Post a notification that opens MainActivity with the given intent when it's
     * tapped. Toga's push messages use this.
     *
     * @param tag Identifies the notification. The intent's data URI must also be
     *     unique to the notification.
     */
    static void postNotification(
        Context context, String tag, Intent tap, String title, String body, String level
    ) {
        PendingIntent open = openIntent(context, tap, 0);
        post(context, tag, builder(context, open, title, body, level).build());
    }

    // A missing notification permission is handled by catching SecurityException.
    @SuppressLint("MissingPermission")
    private static void post(Context context, String tag, Notification notification) {
        try {
            NotificationManagerCompat.from(context).notify(tag, 0, notification);
        } catch (SecurityException e) {
            // The app doesn't have permission to post notifications.
            Log.w(TAG, "Can't post the notification " + tag, e);
        }
    }

    /** Build an alarm's notification. */
    static Notification notification(
        Context context, String id, String title, String body, String level
    ) {
        boolean ringing = RINGING.equals(level);
        boolean alarm = ringing || "ALARM".equals(level);
        NotificationCompat.Builder builder = builder(
            context, openIntent(context, id, ringing), title, body, level
        );
        if (alarm) {
            builder
                .setCategory(NotificationCompat.CATEGORY_ALARM)
                // Android opens this by itself, so it doesn't mean the user answered.
                .setFullScreenIntent(openIntent(context, id, false), true);
        }
        if (ringing) {
            PendingIntent answer = PendingIntent.getService(
                context,
                0,
                AlarmRinger.answerIntent(context, id),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
            );
            builder
                .setForegroundServiceBehavior(
                    NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE
                )
                .setDeleteIntent(answer)
                .addAction(0, "Stop", answer);
        }
        Notification notification = builder.build();
        if (alarm && !ringing) {
            // Repeat the sound until the user responds.
            notification.flags |= Notification.FLAG_INSISTENT;
        }
        return notification;
    }

    /** Start building a notification with the details that all of them have. */
    private static NotificationCompat.Builder builder(
        Context context, PendingIntent open, String title, String body, String level
    ) {
        return new NotificationCompat.Builder(context, channel(context, level))
            // The status bar only uses an icon's alpha channel, so the full-color app
            // icon would show as a blank square. Use the system's reminder bell.
            .setSmallIcon(android.R.drawable.ic_popup_reminder)
            .setContentTitle(title)
            .setContentText(body)
            .setContentIntent(open)
            .setAutoCancel(true)
            .setPriority(priority(level));
    }

    /** An intent that opens MainActivity with an alarm's ID. */
    private static PendingIntent openIntent(
        Context context, String id, boolean answered
    ) {
        Intent intent = new Intent(context, MainActivity.class);
        intent.setData(alarmUri(id));
        intent.putExtra(ALARM_ID, id);
        intent.putExtra(ANSWERED, answered);
        // Extras don't make a PendingIntent unique, but its request code does.
        return openIntent(context, intent, answered ? 1 : 0);
    }

    /**
     * Wrap an intent that opens MainActivity. If the app is running, the existing
     * activity receives the intent through onNewIntent.
     */
    private static PendingIntent openIntent(
        Context context, Intent intent, int requestCode
    ) {
        intent.setFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK
            | Intent.FLAG_ACTIVITY_SINGLE_TOP
            | Intent.FLAG_ACTIVITY_CLEAR_TOP
        );
        return PendingIntent.getActivity(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
    }

    /** The data URI that makes an alarm's intents unique to it. */
    static Uri alarmUri(String id) {
        return Uri.fromParts("toga-alarm", id, null);
    }

    private static Intent alarmIntent(Context context, String id) {
        Intent intent = new Intent(context, AlarmReceiver.class);
        intent.setData(alarmUri(id));
        return intent;
    }

    /** Notification priority, for Android versions before notification channels. */
    private static int priority(String level) {
        if ("PASSIVE".equals(level)) {
            return NotificationCompat.PRIORITY_LOW;
        } else if ("TIME_SENSITIVE".equals(level)) {
            return NotificationCompat.PRIORITY_HIGH;
        } else if ("ALARM".equals(level) || RINGING.equals(level)) {
            return NotificationCompat.PRIORITY_MAX;
        }
        return NotificationCompat.PRIORITY_DEFAULT;
    }

    /** Return the ID of the notification channel for a level, creating it if needed. */
    static String channel(Context context, String level) {
        if (level == null) {
            level = "NORMAL";
        }
        String id = "toga_alarms_" + level;
        if (Build.VERSION.SDK_INT < 26) {
            return id;
        }

        NotificationManager manager = context.getSystemService(NotificationManager.class);
        if (manager.getNotificationChannel(id) == null) {
            NotificationChannel channel;
            if ("PASSIVE".equals(level)) {
                channel = new NotificationChannel(
                    id, "Silent notifications", NotificationManager.IMPORTANCE_LOW
                );
            } else if ("TIME_SENSITIVE".equals(level)) {
                channel = new NotificationChannel(
                    id, "Urgent notifications", NotificationManager.IMPORTANCE_HIGH
                );
            } else if ("ALARM".equals(level)) {
                channel = new NotificationChannel(
                    id, "Alarms", NotificationManager.IMPORTANCE_HIGH
                );
                channel.setSound(
                    RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM),
                    new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                );
            } else if (RINGING.equals(level)) {
                // AlarmRinger makes the sound.
                channel = new NotificationChannel(
                    id, "Alarms", NotificationManager.IMPORTANCE_HIGH
                );
                channel.setSound(null, null);
            } else {
                channel = new NotificationChannel(
                    id, "Notifications", NotificationManager.IMPORTANCE_DEFAULT
                );
            }
            manager.createNotificationChannel(channel);
        }
        return id;
    }
}
