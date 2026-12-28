{{ component_header("Alarms") }}

## Usage

An alarm is a moment in the future when your app wants to do something, such as remind the user that their tea is ready. Alarms are managed with the [`toga.App.alarms`][] attribute. An alarm can show a notification when it comes due, call a handler in your app, or both:

```python
from datetime import timedelta

import toga


class MyApp(toga.App):
    ...

    def start_tea_timer(self, widget, **kwargs):
        self.alarms.schedule(
            timedelta(minutes=4),
            on_alarm=self.tea_ready,
            notification=toga.Notification("Tea", "Your tea is ready."),
        )

    def tea_ready(self, service, alarm, *, delivery, **kwargs):
        self.main_window.title = "Tea is ready"
```

The time of an alarm can be given as a `timedelta` from now, or as a `datetime`. A naive `datetime` is interpreted as local time.

The notification is shown by the platform when the alarm comes due, whether or not the app is running. The handler is only called while the app is in the foreground, so the `delivery` argument says how the alarm reached it:

- [`AlarmDelivery.ON_TIME`][toga.constants.AlarmDelivery.ON_TIME]: the alarm came due while the app was in the foreground.
- [`AlarmDelivery.ACTIVATED`][toga.constants.AlarmDelivery.ACTIVATED]: the alarm came due while the app was closed or in the background, and the user then tapped its notification.
- [`AlarmDelivery.MISSED`][toga.constants.AlarmDelivery.MISSED]: the alarm came due while the app was closed or in the background, and the app has since started or returned to the foreground. Missed alarms are delivered one at a time, oldest first.

Alarms are saved, so they survive the app being closed or the device restarting. For the same reason, a handler must be a method of the app, or a function defined at the top level of a module, so that Toga can find it again after the app restarts. If an alarm doesn't have a handler, it is delivered to [`App.on_alarm()`][toga.App.on_alarm]. Any data passed to [`Alarms.schedule()`][toga.services.alarms.Alarms.schedule] must be JSON-serializable, and is available to the handler as [`Alarm.data`][toga.Alarm.data].

Every alarm has an ID. Scheduling an alarm with the ID of a pending alarm replaces that alarm. Pending alarms can be listed by iterating over `app.alarms`, retrieved by ID with `app.alarms[id]`, and cancelled with [`Alarms.cancel()`][toga.services.alarms.Alarms.cancel] or [`Alarms.clear()`][toga.services.alarms.Alarms.clear]. An alarm stops being pending once it's delivered to its handler.

### Permissions

Showing notifications requires permission from the user. The first time an alarm with a notification is scheduled, Toga asks for permission, unless it has asked before. If the user refuses, the alarm is still delivered to its handler, but no notification is shown. You can check for permission with [`Alarms.has_permission`][toga.services.alarms.Alarms.has_permission], and ask for it explicitly with [`Alarms.request_permission()`][toga.services.alarms.Alarms.request_permission]. Asking explicitly lets you explain why your app needs notifications before the platform's prompt appears.

### Notification levels

A notification has a [`NotificationLevel`][toga.constants.NotificationLevel] that controls how insistent it is: `PASSIVE`, `NORMAL`, `TIME_SENSITIVE`, or `ALARM`. `ALARM` notifications need an additional permission, which can be checked with [`Alarms.has_alarm_permission`][toga.services.alarms.Alarms.has_alarm_permission] and requested with [`Alarms.request_alarm_permission()`][toga.services.alarms.Alarms.request_alarm_permission]. If the platform can't show a notification at the requested level, or the app doesn't have permission to, the notification is shown at the highest level that is available.

An `ALARM` notification rings until the user answers it, by opening the app from the notification, or by stopping or dismissing it. An app can also have its own way to answer an alarm, such as a button; to stop the ringing, call [`Alarms.stop_ringing()`][toga.services.alarms.Alarms.stop_ringing]. Your app shouldn't do this as soon as its handler is called, because Android can open the app full screen without the user touching the device.

## Notes

- Apps that use alarms must be configured with the permissions they need. The permissions required are platform specific:
    - Android: `android.permission.POST_NOTIFICATIONS` must be declared. For alarms to come due exactly on time, `android.permission.SCHEDULE_EXACT_ALARM` must also be declared. `ALARM` notifications also require `android.permission.USE_FULL_SCREEN_INTENT`. To keep ringing and vibrating until the user answers, even if the device is set to vibrate, they need `android.permission.VIBRATE`, `android.permission.FOREGROUND_SERVICE` and `android.permission.FOREGROUND_SERVICE_SYSTEM_EXEMPTED` as well. Without those, Android repeats the notification's sound instead, if the device's settings let it play.
    - iOS: `ALARM` notifications require `NSAlarmKitUsageDescription`, a message that tells the user why the app needs to ring alarms. To declare it, add `info.NSAlarmKitUsageDescription` to the app's iOS configuration.
- On iOS, the minimum supported version for alarms is iOS 15.
- On iOS, `ALARM` notifications need iOS 26 or later. They use AlarmKit, so they ring even if the device is in Silent mode or a Focus. If iOS can't ring an alarm, the notification is shown at the `TIME_SENSITIVE` level instead. Notifications at other levels don't play a sound when the device is in Silent mode.
- On iOS, `ALARM` notifications need a Swift class that Briefcase's default iOS template doesn't include. Generate the app from the `alarms` branch of [`kattni/briefcase-iOS-Xcode-template`](https://github.com/kattni/briefcase-iOS-Xcode-template) instead, by adding `template = "https://github.com/kattni/briefcase-iOS-Xcode-template"` and `template_branch = "alarms"` to the app's iOS configuration.
- On iOS, an app can have at most 64 pending notifications, not counting alarms that ring. If more than 64 alarms have notifications, the soonest 64 are registered, and the rest are registered as earlier alarms come due and the app returns to the foreground.
- On Android, alarms need Java classes that Briefcase's default Android template doesn't include. Generate the app from the `alarms` branch of [`kattni/briefcase-android-gradle-template`](https://github.com/kattni/briefcase-android-gradle-template) instead, by adding `template = "https://github.com/kattni/briefcase-android-gradle-template"` and `template_branch = "alarms"` to the app's Android configuration.
- On Android, if the app doesn't have permission to schedule exact alarms, the platform can deliver an alarm late, by several minutes while the device is idle.
- On Android, the permissions for `ALARM` notifications are granted on system Settings screens, so [`Alarms.request_alarm_permission()`][toga.services.alarms.Alarms.request_alarm_permission] takes the user out of the app briefly.

## Reference

::: toga.services.alarms.Alarms

::: toga.Alarm

::: toga.Notification

::: toga.services.alarms.OnAlarmHandler
