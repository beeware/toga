from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from rubicon.objc import (
    Block,
    NSInteger,
    NSObject,
    NSUInteger,
    at,
    objc_block,
    objc_id,
    objc_property,
    send_message,
)

from toga_iOS import libs as iOS
from toga_iOS.libs import (
    UNAuthorizationStatus,
    UNNotificationInterruptionLevel,
    UNNotificationPresentationOptions,
)

from ..app import AppProbe

LEVELS = {
    UNNotificationInterruptionLevel.Passive: "PASSIVE",
    UNNotificationInterruptionLevel.Active: "NORMAL",
    UNNotificationInterruptionLevel.TimeSensitive: "TIME_SENSITIVE",
}


class TogaTestNotificationSettings(NSObject):
    # Stands in for UNNotificationSettings, which can't be created directly.
    authorizationStatus = objc_property(NSInteger)


class TogaTestNotificationResponse(NSObject):
    # Stands in for UNNotificationResponse, and the UNNotification and
    # UNNotificationRequest it holds, none of which can be created directly.
    notification = objc_property(weak=True)
    request = objc_property(weak=True)
    identifier = objc_property()
    trigger = objc_property()
    content = objc_property()


def notification_response(identifier, trigger=None, content=None):
    """A stand-in for a notification response, which is also its own notification
    and request."""
    response = TogaTestNotificationResponse.alloc().init()
    response.notification = response
    response.request = response
    response.identifier = identifier
    response.trigger = trigger
    response.content = content
    return response


class AlarmsProbe(AppProbe):
    supports_alarm_level = True
    registers_plain_alarms = False
    max_pending = 64
    removes_orphans = True

    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)

        # The current permissions, and the user's answers if they're asked.
        self._status = UNAuthorizationStatus.NotDetermined
        self._answer = False
        self._alarm_answer = False

        self.center = Mock()
        self.center.getNotificationSettingsWithCompletionHandler.side_effect = (
            self._get_settings
        )
        self.center.requestAuthorizationWithOptions.side_effect = (
            self._request_authorization
        )
        monkeypatch.setattr(
            iOS,
            "UNUserNotificationCenter",
            Mock(**{"currentNotificationCenter.return_value": self.center}),
        )

        # Stands in for the Swift class that wraps AlarmKit.
        self.alarm_kit = Mock()
        self.alarm_kit.isAuthorized.return_value = False
        self.alarm_kit.requestAuthorization.side_effect = self._request_alarm
        self.alarm_kit.syncAlarms.side_effect = self._sync_alarms
        self._ringing = {}
        self._refuse_alarms = False
        monkeypatch.setattr(iOS, "TogaAlarmKit", self.alarm_kit)

    def _get_settings(self, completionHandler):
        settings = TogaTestNotificationSettings.alloc().init()
        settings.authorizationStatus = self._status
        completionHandler.func(settings.ptr)

    def _request_authorization(self, options, completionHandler):
        self._status = (
            UNAuthorizationStatus.Authorized
            if self._answer
            else UNAuthorizationStatus.Denied
        )
        completionHandler.func(self._answer, None)

    def _request_alarm(self, completion):
        self.alarm_kit.isAuthorized.return_value = self._alarm_answer
        completion.func(self._alarm_answer)

    def _sync_alarms(self, alarms, refused):
        self._ringing = {}
        for alarm in alarms:
            if self._refuse_alarms:
                refused.func(at(alarm["uuid"]).ptr, at("limit reached").ptr)
            else:
                title, _, body = alarm["title"].partition("\n")
                self._ringing[alarm["id"]] = {
                    "time": alarm["time"],
                    "title": title,
                    "body": body or None,
                    "level": "ALARM",
                }

    def grant_permission(self):
        self._status = UNAuthorizationStatus.Authorized

    def allow_permission(self):
        self._answer = True

    def grant_alarm_permission(self):
        self.alarm_kit.isAuthorized.return_value = True

    def allow_alarm_permission(self):
        self._alarm_answer = True

    def remove_alarm_level(self):
        self.alarm_kit.isAvailable.return_value = False

    def refuse_alarms(self):
        self._refuse_alarms = True

    def registered(self):
        """The alarms registered with the notification center or AlarmKit, by ID."""
        registered = {}
        for name, args, _ in self.center.method_calls:
            if name == "addNotificationRequest":
                request = args[0]
                content = request.content
                components = request.trigger.dateComponents
                assert components.timeZone.secondsFromGMT == 0
                time = datetime(
                    components.year,
                    components.month,
                    components.day,
                    components.hour,
                    components.minute,
                    components.second,
                    tzinfo=UTC,
                )
                registered[str(request.identifier)] = {
                    "time": time.timestamp(),
                    "title": str(content.title),
                    "body": None if content.body is None else str(content.body),
                    "level": LEVELS[content.interruptionLevel],
                }
            elif name == "removePendingNotificationRequestsWithIdentifiers":
                for id in args[0]:
                    registered.pop(str(id), None)
        # An alarm must not both ring and show a notification.
        assert not registered.keys() & self._ringing.keys()
        return registered | self._ringing

    def tap(self, id):
        if self.registered()[id]["level"] == "ALARM":
            # Tap the Open button on a ringing alarm.
            self.alarm_kit.setOpenHandler.call_args.args[0].func(at(id).ptr)
            return

        response = notification_response(id)

        # The delegate is called through the Objective-C runtime, with the
        # completion handler passed as a block.
        completed = Mock()
        send_message(
            self.app._impl.notification_delegate,
            "userNotificationCenter:didReceiveNotificationResponse:"
            "withCompletionHandler:",
            None,
            response,
            Block(completed, None),
            restype=None,
            argtypes=[objc_id, objc_id, objc_block],
        )
        completed.assert_called_once_with()

    def assert_ringing_stopped(self):
        self.alarm_kit.stopRinging.assert_called_once_with()

    def fire(self, id):
        pytest.skip("iOS doesn't report alarms coming due while the app is running")

    def foreground_presentation(self):
        presented = Mock()
        send_message(
            self.app._impl.notification_delegate,
            "userNotificationCenter:willPresentNotification:withCompletionHandler:",
            None,
            notification_response("alarm"),
            Block(presented, None, NSUInteger),
            restype=None,
            argtypes=[objc_id, objc_id, objc_block],
        )
        options = UNNotificationPresentationOptions(presented.call_args.args[0])
        return {option.name.lower() for option in options}

    def assert_orphans_removed(self):
        self.center.removeAllPendingNotificationRequests.assert_called_once_with()
