{{ component_header("Push") }}

## Usage

A push message is sent to your app by your own server, through Apple Push Notification service (APNs) on iOS, and Firebase Cloud Messaging (FCM) on Android. A message can show a notification, carry data for the app, or both. Push messages are managed with the [`toga.App.push`][] attribute.

To receive push messages, the app registers with the platform, and sends the token it gets back to your server. Register every time the app starts, because the token can change:

```python
import toga
from toga.platform import current_platform


class MyApp(toga.App):
    ...

    async def on_running(self):
        token = await self.push.register()
        await send_token_to_my_server(current_platform, token)

    def on_push(self, service, message, *, delivery, **kwargs):
        if chat_id := message.data.get("chat_id"):
            self.open_chat(chat_id)
```

The token is an APNs device token on iOS, and a Firebase installation ID on Android, so your server needs to know the platform to send a message to it. On Android, address the message to the installation ID with the `fid` field of an FCM message. [Sending push messages from your server](../../../how-to/send-push-messages.md) shows what your server needs, with examples in Python.

When a message reaches the app, it is delivered to [`App.on_push()`][toga.App.on_push] as a [`PushMessage`][toga.PushMessage]. The `delivery` argument says how the message reached the app:

- [`PushDelivery.RECEIVED`][toga.constants.PushDelivery.RECEIVED]: the message arrived while the app was in the foreground. Its notification is also shown.
- [`PushDelivery.ACTIVATED`][toga.constants.PushDelivery.ACTIVATED]: the user tapped the message's notification. If the app wasn't running, it is started first.

A message that arrives while the app is in the background, and whose notification the user doesn't tap, doesn't reach the app.

### Permissions

Showing notifications requires permission from the user. The first time the app registers, Toga asks for permission, unless it has asked before. This is the same permission that [alarms][toga.services.alarms.Alarms] use, and can be checked with [`Alarms.has_permission`][toga.services.alarms.Alarms.has_permission]. If the user refuses, the app is still registered, and messages that arrive while the app is in the foreground still reach it, but no notifications are shown.

## Notes

- Apps that use push messages must be configured for them. In Briefcase, declare the `permission.notifications` permission, which adds `android.permission.POST_NOTIFICATIONS` on Android. The rest of the configuration is platform specific:
    - iOS: the app needs the `aps-environment` entitlement. In Briefcase, add `entitlement."aps-environment" = "development"` to the iOS section of your app's configuration. Apps distributed through the App Store or TestFlight use `"production"`.
    - Android: the app needs a Firebase project. Download the `google-services.json` file for your app from the Firebase console, and set `google_services_json` in the Android section of your app's Briefcase configuration to its path. Briefcase's default Android template doesn't support push messages, so generate the app from the `push-notifications` branch of [`kattni/briefcase-android-gradle-template`](https://github.com/kattni/briefcase-android-gradle-template) instead, by adding `template = "https://github.com/kattni/briefcase-android-gradle-template"` and `template_branch = "push-notifications"` to the app's Android configuration.
- On iOS, a message without a notification doesn't reach the app.
- On Android, a message delivered because the user tapped its notification only includes the message's data, not its notification.
- On Android, push messages require a device or emulator with Google Play services. Emulators need a system image that includes them, such as a `google_apis` image.
- Push messages don't wake the app in the background, so a message can't run code unless the app is in the foreground, or the user taps its notification.

## Reference

::: toga.services.push.Push

::: toga.PushMessage

::: toga.services.push.OnPushHandler
