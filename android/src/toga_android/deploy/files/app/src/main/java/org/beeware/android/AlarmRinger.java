package org.beeware.android;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Build;
import android.os.IBinder;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.Settings;
import android.service.notification.StatusBarNotification;
import android.util.Log;

import androidx.core.app.NotificationManagerCompat;

import java.io.IOException;

/**
 * Rings and vibrates until the user answers an alarm.
 *
 * A notification's own sound isn't enough: some devices don't play it when they're set
 * to vibrate. An app that isn't on the screen needs a foreground service to play sound
 * reliably, so this is one. The notification it has to show is the alarm's.
 */
public class AlarmRinger extends Service {
    private static final String TAG = "AlarmRinger";
    private static final String ANSWER = "org.beeware.android.ANSWER_ALARM";

    private MediaPlayer player;

    // The ID of the service's notification, which is for the latest alarm to ring.
    private int current;

    /**
     * Whether this app can ring. Starting the service without these would crash the
     * app, or make a noise without a notification to stop it.
     */
    private static boolean canRing(Context context) {
        if (
            Build.VERSION.SDK_INT < 26
            || !hasPermission(context, "android.permission.VIBRATE")
            || !NotificationManagerCompat.from(context).areNotificationsEnabled()
            || !AlarmReceiver.canScheduleExactAlarms(context)
        ) {
            return false;
        }
        if (
            Build.VERSION.SDK_INT >= 28
            && !hasPermission(context, "android.permission.FOREGROUND_SERVICE")
        ) {
            return false;
        }
        if (
            Build.VERSION.SDK_INT >= 34
            && !hasPermission(
                context, "android.permission.FOREGROUND_SERVICE_SYSTEM_EXEMPTED"
            )
        ) {
            return false;
        }

        // The user can turn off each of an app's notification channels.
        NotificationChannel channel = context.getSystemService(NotificationManager.class)
            .getNotificationChannel(
                AlarmReceiver.channel(context, AlarmReceiver.RINGING)
            );
        return channel.getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    private static boolean hasPermission(Context context, String permission) {
        return context.checkSelfPermission(permission)
            == PackageManager.PERMISSION_GRANTED;
    }

    /** Start ringing, and show the alarm's notification. Returns false if it can't. */
    static boolean start(Context context, String id, String title, String body) {
        if (!canRing(context)) {
            return false;
        }
        Intent intent = new Intent(context, AlarmRinger.class);
        intent.putExtra(AlarmReceiver.EXTRA_ID, id);
        intent.putExtra(AlarmReceiver.EXTRA_TITLE, title);
        intent.putExtra(AlarmReceiver.EXTRA_BODY, body);
        try {
            context.startForegroundService(intent);
            return true;
        } catch (IllegalStateException e) {
            // Android doesn't allow a foreground service to start right now.
            Log.w(TAG, "Can't ring alarm " + id, e);
            return false;
        }
    }

    /** Stop ringing, and remove the notifications of all the alarms that rang. */
    static void stop(Context context) {
        context.stopService(new Intent(context, AlarmRinger.class));
        // If the app can't use this service, an alarm's notification repeats its own
        // sound until it's removed.
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        for (StatusBarNotification shown : manager.getActiveNotifications()) {
            if (Notification.CATEGORY_ALARM.equals(shown.getNotification().category)) {
                manager.cancel(shown.getTag(), shown.getId());
            }
        }
    }

    /**
     * An intent for when the user answers an alarm from its notification. This stops
     * the ringing, but only removes that alarm's notification.
     */
    static Intent answerIntent(Context context, String id) {
        Intent intent = new Intent(context, AlarmRinger.class);
        intent.setAction(ANSWER);
        intent.setData(AlarmReceiver.alarmUri(id));
        intent.putExtra(AlarmReceiver.EXTRA_ID, id);
        return intent;
    }

    private static int notificationId(String id) {
        // A service's notification can't have a tag, and its ID can't be 0.
        int hash = id.hashCode();
        return hash == 0 ? 1 : hash;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String id = intent.getStringExtra(AlarmReceiver.EXTRA_ID);
        int notification = notificationId(id);
        NotificationManager manager = getSystemService(NotificationManager.class);

        if (ANSWER.equals(intent.getAction())) {
            if (notification != current) {
                // The service's notification is for another alarm, so leave it.
                stopForeground(STOP_FOREGROUND_DETACH);
                manager.cancel(notification);
            }
            stopSelf();
            return START_NOT_STICKY;
        }

        String title = intent.getStringExtra(AlarmReceiver.EXTRA_TITLE);
        String body = intent.getStringExtra(AlarmReceiver.EXTRA_BODY);
        if (current != 0 && current != notification) {
            // Another alarm is ringing, so leave its notification where it is. Don't do
            // this otherwise: if Android restarted this service after stopping the app,
            // the service would lose its permission to ring from the background.
            stopForeground(STOP_FOREGROUND_DETACH);
        }
        try {
            startForeground(
                notification,
                AlarmReceiver.notification(
                    this, id, title, body, AlarmReceiver.RINGING
                )
            );
        } catch (IllegalStateException e) {
            // Android stopped the app while it was ringing, then restarted this
            // service, but won't let it ring from the background. This happens if more
            // than one alarm was ringing.
            Log.w(TAG, "Can't ring alarm " + id + " again", e);
            manager.cancel(notification);
            AlarmReceiver.postNotification(this, id, title, body, "ALARM");
            stopSelf(startId);
            return START_NOT_STICKY;
        }
        current = notification;
        if (player == null) {
            ring();
        }
        // If Android has to stop the app, try to ring again afterwards.
        return START_REDELIVER_INTENT;
    }

    private void ring() {
        // Alarm sounds use the device's alarm volume, even when it's set to vibrate.
        AudioAttributes attributes = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ALARM)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build();

        // Half a second on, half a second off, repeating from the start.
        getSystemService(Vibrator.class).vibrate(
            VibrationEffect.createWaveform(new long[] {0, 500, 500}, 0), attributes
        );

        player = new MediaPlayer();
        player.setAudioAttributes(attributes);
        player.setLooping(true);
        Uri sound = Settings.System.DEFAULT_ALARM_ALERT_URI;
        try {
            player.setDataSource(this, sound);
            player.prepare();
            player.start();
        } catch (IOException | RuntimeException e) {
            // The alarm still vibrates.
            Log.e(TAG, "Can't play " + sound, e);
        }
    }

    @Override
    public void onDestroy() {
        if (player != null) {
            player.release();
            getSystemService(Vibrator.class).cancel();
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
