from unittest.mock import Mock

from rubicon.objc import (
    Block,
    NSUInteger,
    ObjCClass,
    objc_block,
    objc_id,
    objc_method,
    send_message,
)

from toga.constants import PushDelivery
from toga_iOS import libs as iOS
from toga_iOS.libs import (
    NSData,
    UNMutableNotificationContent,
    UNPushNotificationTrigger,
)

from .app import AppProbe
from .services.alarms import notification_response

NSError = ObjCClass("NSError")


class TogaTestPushTrigger(UNPushNotificationTrigger):
    @objc_method
    def init(self):
        # Only iOS can create push triggers; UNNotificationTrigger's init raises an
        # exception, so don't call it.
        return self


class PushProbe(AppProbe):
    taps_include_notification = True

    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)
        # iOS reports registration to the app delegate.
        self.delegate = self.native.delegate

        self.application = Mock()
        monkeypatch.setattr(
            iOS, "UIApplication", Mock(sharedApplication=self.application)
        )

    @property
    def registrations(self):
        """How many times the app has asked the platform to register."""
        return self.application.registerForRemoteNotifications.call_count

    def complete_registration(self):
        """Report that the app has registered, and return the token it should get."""
        token = bytes(range(32))
        self.delegate.application(
            None,
            didRegisterForRemoteNotificationsWithDeviceToken=NSData.dataWithBytes(
                token, length=len(token)
            ),
        )
        return token.hex()

    def fail_registration(self, message):
        self.delegate.application(
            None,
            didFailToRegisterForRemoteNotificationsWithError=NSError.errorWithDomain(
                "TogaTest", code=1, userInfo={"NSLocalizedDescription": message}
            ),
        )

    def deliver(self, notification, data, delivery):
        """Deliver a push message to the app, as a foreground notification or a tap
        on its notification."""
        content = UNMutableNotificationContent.alloc().init()
        content.title = notification.title
        content.body = notification.body
        content.userInfo = {
            "aps": {"alert": {"title": notification.title, "body": notification.body}},
            **data,
        }
        response = notification_response(
            "push",
            trigger=TogaTestPushTrigger.alloc().init(),
            content=content,
        )

        # The delegate is called through the Objective-C runtime, with the
        # completion handler passed as a block.
        completed = Mock()
        if delivery == PushDelivery.RECEIVED:
            selector = (
                "userNotificationCenter:willPresentNotification:withCompletionHandler:"
            )
            handler = Block(completed, None, NSUInteger)
        else:
            selector = (
                "userNotificationCenter:didReceiveNotificationResponse:"
                "withCompletionHandler:"
            )
            handler = Block(completed, None)
        send_message(
            self.app._impl.notification_delegate,
            selector,
            None,
            response,
            handler,
            restype=None,
            argtypes=[objc_id, objc_id, objc_block],
        )
        completed.assert_called_once()
