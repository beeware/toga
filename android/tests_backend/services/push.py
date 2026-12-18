import json
from unittest.mock import Mock

from android.content import Intent

import toga_android.services.push
from toga.constants import PushDelivery
from toga_android.app import NewIntentListener
from toga_android.services.push import MESSAGE_ID_EXTRA

from ..app import AppProbe


class PushProbe(AppProbe):
    # A tapped notification's intent doesn't include the notification.
    taps_include_notification = False

    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)
        self.service = Mock()
        monkeypatch.setattr(toga_android.services.push, "PushService", self.service)

    @property
    def registrations(self):
        """How many times the app has asked the platform to register."""
        return self.service.register.call_count

    def complete_registration(self):
        """Report that the app has registered, and return the token it should get."""
        token = "test-installation-id"
        self.app._impl._listener.onPushRegistered(token)
        return token

    def fail_registration(self, message):
        self.app._impl._listener.onPushRegistrationFailed(message)

    def deliver(self, notification, data, delivery):
        """Deliver a push message to the app, as PushService does for a message in the
        foreground, or as a tap on its notification."""
        if delivery == PushDelivery.RECEIVED:
            self.app._impl._listener.onPush(
                notification.title, notification.body, json.dumps(data)
            )
        else:
            intent = Intent()
            for key, value in data.items():
                intent.putExtra(key, value)
            # Firebase adds extras of its own.
            intent.putExtra("from", "1234567890")
            intent.putExtra(MESSAGE_ID_EXTRA, "0:1234")
            NewIntentListener(self.app._impl).accept(intent)
            # The tap is only delivered once.
            assert not intent.hasExtra(MESSAGE_ID_EXTRA)
