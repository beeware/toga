from rubicon.objc import py_from_ns

import toga

# for classes that need to be monkeypatched for testing
from toga_iOS import libs as iOS
from toga_iOS.libs import UNPushNotificationTrigger


def push_message(notification):
    """The push message a notification was shown for, or None if the notification
    wasn't for a push message."""
    request = notification.request
    if not isinstance(request.trigger, UNPushNotificationTrigger):
        return None

    content = request.content
    # The payload's "aps" entry holds the notification itself; the rest is the
    # message's data.
    data = py_from_ns(content.userInfo)
    data.pop("aps", None)
    return toga.PushMessage(
        toga.Notification(str(content.title), str(content.body) or None), data
    )


class Push:
    def __init__(self, interface):
        self.interface = interface

    def register(self):
        # iOS reports the result to the app delegate.
        iOS.UIApplication.sharedApplication.registerForRemoteNotifications()

    def registered(self, device_token):
        # APNs device tokens are usually sent to servers as hex.
        self.interface._registered(py_from_ns(device_token).hex())

    def registration_failed(self, error):
        self.interface._registration_failed(
            RuntimeError(
                f"Unable to register for push messages ({error.localizedDescription})"
            )
        )
