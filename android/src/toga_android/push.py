import json

import toga

try:
    from org.beeware.android import PushService
except ImportError:  # pragma: no cover
    # Only apps generated from a template that supports push messages, with a
    # google_services_json setting, include PushService. The testbed doesn't, and
    # replaces PushService, so this is marked no-cover.
    class PushService:
        @staticmethod
        def register():
            toga.App.app.push._registration_failed(
                RuntimeError(
                    "Push messages need Firebase, and a Briefcase template that "
                    "supports them. See the Toga push documentation, and regenerate "
                    "the app."
                )
            )


# The intent extra that carries a push message's ID to MainActivity when its
# notification is tapped. Firebase and PushService use the same name.
MESSAGE_ID_EXTRA = "google.message_id"


def received_message(title, body, data):
    """The push message for a message PushService received in the foreground. A
    message without a notification has no title or body."""
    has_notification = title is not None or body is not None
    notification = toga.Notification(title or "", body) if has_notification else None
    return toga.PushMessage(notification, json.loads(data))


def tapped_message(intent):
    """The push message for a tap on a push message's notification. The intent doesn't
    include the notification, only the message's data."""
    extras = intent.getExtras()
    # Firebase adds its own extras, whose names FCM doesn't allow for data.
    return toga.PushMessage(
        data={
            key: extras.getString(key)
            for key in extras.keySet().toArray()
            if key not in {"from", "collapse_key", "message_type"}
            and not key.startswith(("google", "gcm"))
        }
    )


class Push:
    def __init__(self, interface):
        self.interface = interface

    def register(self):
        # PushService reports the result to the app.
        PushService.register()
