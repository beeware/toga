package org.beeware.android;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Restores Toga alarms after the device restarts or the app is updated, because
 * Android clears registered alarms in both cases.
 *
 * Toga saves its alarms in data/toga/alarms.json in the app's files directory. This
 * receiver only reads that file; Toga's Python code is the only writer.
 */
public class BootReceiver extends BroadcastReceiver {
    private static final String TAG = "BootReceiver";

    // The saved file format version this receiver understands.
    private static final int FILE_VERSION = 1;

    @Override
    public void onReceive(Context context, Intent intent) {
        String action = intent.getAction();
        if (
            !Intent.ACTION_BOOT_COMPLETED.equals(action)
            && !Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)
        ) {
            return;
        }

        File file = new File(context.getFilesDir(), "data/toga/alarms.json");
        if (!file.exists()) {
            return;
        }

        JSONArray alarms;
        try {
            JSONObject saved = new JSONObject(read(file));
            if (saved.getInt("version") != FILE_VERSION) {
                Log.w(TAG, "Saved alarms have an unknown version; not restoring them");
                return;
            }
            alarms = saved.getJSONArray("alarms");
        } catch (IOException | JSONException e) {
            Log.w(TAG, "Can't read the saved alarms; not restoring them", e);
            return;
        }

        long now = System.currentTimeMillis();
        for (int i = 0; i < alarms.length(); i++) {
            try {
                JSONObject alarm = alarms.getJSONObject(i);
                String id = alarm.getString("id");
                long time = (long) (alarm.getDouble("time") * 1000);

                String title = null;
                String body = null;
                String level = null;
                if (!alarm.isNull("notification")) {
                    JSONObject notification = alarm.getJSONObject("notification");
                    title = notification.getString("title");
                    body = notification.isNull("body") ? null : notification.getString("body");
                    level = notification.getString("level");
                    if ("ALARM".equals(level) && !AlarmReceiver.canShowAlarms(context)) {
                        level = "TIME_SENSITIVE";
                    }
                }

                if (time > now) {
                    AlarmReceiver.schedule(context, id, time, title, body, level);
                } else if (title != null) {
                    // The alarm came due while the device was off. Show its
                    // notification now, but at NORMAL at most, so an overdue ALARM
                    // doesn't ring full screen at boot. The app delivers the alarm
                    // to its handler the next time it runs.
                    if (!"PASSIVE".equals(level)) {
                        level = "NORMAL";
                    }
                    AlarmReceiver.postNotification(context, id, title, body, level);
                }
            } catch (JSONException e) {
                Log.w(TAG, "Can't restore a saved alarm", e);
            }
        }
    }

    private static String read(File file) throws IOException {
        try (InputStream input = new FileInputStream(file)) {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        }
    }
}
