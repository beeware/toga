from android.content import Context, Intent
from android.content.pm import PackageManager
from android.net import Uri
from android.os import Build

import toga
from toga.constants import NotificationLevel

try:
    from org.beeware.android import AlarmReceiver
except ImportError:  # pragma: no cover
    # Apps generated from templates without alarm support don't include
    # AlarmReceiver. We can't test this in CI, so it's marked no-cover.
    class AlarmReceiver:
        @staticmethod
        def schedule(*args):
            raise RuntimeError(
                "This app was generated from a Briefcase template that doesn't "
                "support alarms. See the Toga alarms documentation for a template "
                "that does, and regenerate the app."
            )

        @staticmethod
        def cancel(*args):
            pass

        @staticmethod
        def stopRinging(*args):
            pass


# The intent extra that carries an alarm's ID to MainActivity when its notification
# is tapped, and the one that says the alarm was ringing. AlarmReceiver uses the same
# names.
ALARM_ID_EXTRA = "org.beeware.android.ALARM_ID"
ANSWERED_EXTRA = "org.beeware.android.ANSWERED"

# Manifest.permission.POST_NOTIFICATIONS doesn't exist before API level 33. On those
# versions, ContextCompat.checkSelfPermission reports whether notifications are
# enabled instead.
POST_NOTIFICATIONS = "android.permission.POST_NOTIFICATIONS"


def alarm_fired(id):
    # AlarmReceiver calls this when an alarm comes due while the app is running.
    toga.App.app.alarms._fired(id)


class Alarms:
    max_level = NotificationLevel.ALARM

    def __init__(self, interface):
        self.interface = interface
        self.app = interface.app._impl
        self.context = self.app.native.getApplicationContext()
        self.alarm_manager = self.context.getSystemService(Context.ALARM_SERVICE)
        self.notification_manager = self.context.getSystemService(
            Context.NOTIFICATION_SERVICE
        )

    def schedule(self, alarm):
        # AlarmReceiver posts the notification at the alarm time, without Python.
        notification = alarm.notification
        if notification is None:
            title = body = level = None
        else:
            title = notification.title
            body = notification.body
            level = self.interface._notification_level(notification).name

        AlarmReceiver.schedule(
            self.context,
            alarm.id,
            round(alarm.time.timestamp() * 1000),
            title,
            body,
            level,
        )

    def cancel(self, id):
        AlarmReceiver.cancel(self.context, id)

    def answer(self, id):
        AlarmReceiver.answer(self.context, id)

    def stop_ringing(self):
        AlarmReceiver.stopRinging(self.context)

    def has_permission(self):
        return (
            self.app._native_checkSelfPermission(POST_NOTIFICATIONS)
            == PackageManager.PERMISSION_GRANTED
        )

    def request_permission(self, result):
        def request_complete(permissions, results):
            result.set_result(self.has_permission())

        self.app.request_permissions([POST_NOTIFICATIONS], on_complete=request_complete)

    def _can_schedule_exact_alarms(self):
        return Build.VERSION.SDK_INT < 31 or self.alarm_manager.canScheduleExactAlarms()

    def _can_use_full_screen_intent(self):
        return (
            Build.VERSION.SDK_INT < 34
            or self.notification_manager.canUseFullScreenIntent()
        )

    def has_alarm_permission(self):
        return self._can_schedule_exact_alarms() and self._can_use_full_screen_intent()

    def request_alarm_permission(self, result):
        # Both permissions are granted on Settings screens; show each one the app
        # needs in turn. The actions are given as strings because the Settings
        # constants don't exist on Android versions that don't need them.
        package = Uri.parse(f"package:{self.context.getPackageName()}")
        screens = [
            Intent(action, package)
            for action, granted in [
                (
                    "android.settings.REQUEST_SCHEDULE_EXACT_ALARM",
                    self._can_schedule_exact_alarms(),
                ),
                (
                    "android.settings.MANAGE_APP_USE_FULL_SCREEN_INTENT",
                    self._can_use_full_screen_intent(),
                ),
            ]
            if not granted
        ]

        def next_screen(*args):
            if screens:
                self.app.start_activity(screens.pop(0), on_complete=next_screen)
            else:
                result.set_result(self.has_alarm_permission())

        next_screen()
