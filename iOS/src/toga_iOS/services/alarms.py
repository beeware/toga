import sys
import threading
import uuid
from datetime import UTC, datetime

from rubicon.objc import (
    Block,
    NSObject,
    NSUInteger,
    ObjCBlock,
    ObjCInstance,
    objc_id,
    objc_method,
)

import toga
from toga.constants import NotificationLevel, PushDelivery

# for classes that need to be monkeypatched for testing
from toga_iOS import libs as iOS
from toga_iOS.libs import (
    NSCalendar,
    NSDateComponents,
    NSTimeZone,
    UNAuthorizationOptions,
    UNAuthorizationStatus,
    UNCalendarNotificationTrigger,
    UNMutableNotificationContent,
    UNNotificationInterruptionLevel,
    UNNotificationPresentationOptions,
    UNNotificationRequest,
    UNNotificationSound,
    UNUserNotificationCenterDelegate,
)

from .push import push_message

# iOS keeps at most this many pending notifications for an app.
MAX_PENDING = 64

# How long to wait, in seconds, for iOS to report the notification settings.
SETTINGS_TIMEOUT = 5

INTERRUPTION_LEVELS = {
    NotificationLevel.PASSIVE: UNNotificationInterruptionLevel.Passive,
    NotificationLevel.NORMAL: UNNotificationInterruptionLevel.Active,
    NotificationLevel.TIME_SENSITIVE: UNNotificationInterruptionLevel.TimeSensitive,
    # Alarms are only shown as notifications if AlarmKit can't ring them.
    NotificationLevel.ALARM: UNNotificationInterruptionLevel.TimeSensitive,
}


class TogaNotificationDelegate(NSObject, protocols=[UNUserNotificationCenterDelegate]):
    @objc_method
    def userNotificationCenter_willPresentNotification_withCompletionHandler_(
        self, center, notification, completionHandler
    ) -> None:
        if (message := push_message(notification)) is not None:
            toga.App.app.push._received(message, PushDelivery.RECEIVED)

        # Show the notification even when the app is in the foreground.
        ObjCBlock(completionHandler, None, NSUInteger)(
            UNNotificationPresentationOptions.Banner
            | UNNotificationPresentationOptions.List
            | UNNotificationPresentationOptions.Sound
        )

    @objc_method
    def userNotificationCenter_didReceiveNotificationResponse_withCompletionHandler_(
        self, center, response, completionHandler
    ) -> None:
        notification = response.notification
        if (message := push_message(notification)) is not None:
            toga.App.app.push._received(message, PushDelivery.ACTIVATED)
        else:
            toga.App.app.alarms._activated(str(notification.request.identifier))
        ObjCBlock(completionHandler, None)()


def ringing_alarm(alarm):
    """Describe an alarm to TogaAlarmKit."""
    # AlarmKit only shows a title, so put the body on the line below it.
    notification = alarm.notification
    title = "\n".join(filter(None, [notification.title, notification.body]))
    time = alarm.time.timestamp()
    return {
        "id": alarm.id,
        # The UUID depends on all the details, so an alarm that reuses the ID of one
        # that's ringing doesn't replace it.
        "uuid": str(
            uuid.uuid5(uuid.NAMESPACE_OID, f"{alarm.id}\n{time}\n{title}")
        ).upper(),
        "title": title,
        "time": time,
    }


class Alarms:
    max_level = NotificationLevel.ALARM

    def __init__(self, interface):
        self.interface = interface
        self.native = iOS.UNUserNotificationCenter.currentNotificationCenter()
        # The IDs of the alarms this process has registered with iOS as notifications.
        self._registered = set()

        # AlarmKit rings alarms at the ALARM level. It needs iOS 26, and an app that
        # declares NSAlarmKitUsageDescription.
        self.alarm_kit = iOS.TogaAlarmKit
        if self.alarm_kit is None or not self.alarm_kit.isAvailable():
            self.alarm_kit = None
        else:
            self.alarm_kit.setOpenHandler(Block(self._opened, None, objc_id))
        # The UUIDs of the alarms that AlarmKit wouldn't schedule.
        self._refused = set()

        if interface._recovered:
            # The saved alarms couldn't be read, so any pending notifications belong
            # to alarms that Toga no longer knows about.
            self.native.removeAllPendingNotificationRequests()

    def _opened(self, id):
        """The user tapped the Open button on a ringing alarm."""
        self.interface._activated(str(ObjCInstance(id)))

    def schedule(self, alarm):
        # The ID may have belonged to an alarm that has already come due.
        self._registered.discard(alarm.id)
        self.top_up()

    def cancel(self, id):
        self.native.removePendingNotificationRequestsWithIdentifiers([id])
        self._registered.discard(id)
        self.top_up()

    def stop_ringing(self):
        if self.alarm_kit is not None:
            self.alarm_kit.stopRinging()

    def top_up(self):
        """Register the alarms that have notifications with iOS.

        Alarms that can ring are scheduled with AlarmKit. The rest are notifications;
        the soonest are registered, up to iOS's limit.
        """
        now = datetime.now(UTC)
        upcoming = [
            alarm
            for alarm in self.interface
            if alarm.notification is not None and alarm.time > now
        ]

        ringing = self._ring(upcoming)
        wanted = [alarm for alarm in upcoming if alarm.id not in ringing][:MAX_PENDING]
        wanted_ids = {alarm.id for alarm in wanted}

        for alarm in wanted:
            if alarm.id not in self._registered:
                self.native.addNotificationRequest(
                    self._request(alarm), withCompletionHandler=None
                )
        # An alarm that can ring now may have been registered as a notification earlier.
        if dropped := (self._registered | ringing) - wanted_ids:
            self.native.removePendingNotificationRequestsWithIdentifiers(list(dropped))
        self._registered = wanted_ids

    def _ring(self, upcoming):
        """Schedule the alarms that can ring with AlarmKit, and return their IDs."""
        if self.alarm_kit is None:
            return set()

        ringing = [
            ringing_alarm(alarm)
            for alarm in upcoming
            if alarm.notification.level == NotificationLevel.ALARM
        ]
        if ringing and not self.interface.has_alarm_permission:
            ringing = []
        ringing = [alarm for alarm in ringing if alarm["uuid"] not in self._refused]

        loop = self.interface.app.loop

        # AlarmKit calls this on another thread.
        def refused(uuid: objc_id, error: objc_id) -> None:
            loop.call_soon_threadsafe(
                self._refuse, str(ObjCInstance(uuid)), str(ObjCInstance(error))
            )

        self.alarm_kit.syncAlarms(
            ringing, refused=Block(refused, None, objc_id, objc_id)
        )
        return {alarm["id"] for alarm in ringing}

    def _refuse(self, uuid, error):
        """AlarmKit wouldn't schedule an alarm, so show it as a notification instead."""
        print(f"WARNING: iOS can't ring an alarm ({error}).", file=sys.stderr)
        self._refused.add(uuid)
        self.top_up()

    def _request(self, alarm):
        """Build the notification request for an alarm."""
        notification = alarm.notification
        level = self.interface._notification_level(notification)

        content = UNMutableNotificationContent.alloc().init()
        content.title = notification.title
        if notification.body is not None:
            content.body = notification.body
        content.interruptionLevel = INTERRUPTION_LEVELS[level]
        if level != NotificationLevel.PASSIVE:
            content.sound = UNNotificationSound.defaultSound

        # Match the full date and time in UTC, so the alarm fires at a fixed moment,
        # whatever happens to the device's clock or time zone.
        time = alarm.time
        components = NSDateComponents.alloc().init()
        components.calendar = NSCalendar.calendarWithIdentifier("gregorian")
        components.timeZone = NSTimeZone.timeZoneForSecondsFromGMT(0)
        components.year = time.year
        components.month = time.month
        components.day = time.day
        components.hour = time.hour
        components.minute = time.minute
        components.second = time.second
        trigger = UNCalendarNotificationTrigger.triggerWithDateMatchingComponents(
            components, repeats=False
        )

        return UNNotificationRequest.requestWithIdentifier(
            alarm.id, content=content, trigger=trigger
        )

    def has_permission(self):
        # iOS only reports the settings asynchronously, on another thread, so wait
        # for them.
        status = []
        received = threading.Event()

        def settings_received(settings: objc_id) -> None:
            status.append(ObjCInstance(settings).authorizationStatus)
            received.set()

        self.native.getNotificationSettingsWithCompletionHandler(
            Block(settings_received, None, objc_id)
        )
        received.wait(SETTINGS_TIMEOUT)
        return bool(status) and status[0] in {
            UNAuthorizationStatus.Authorized,
            UNAuthorizationStatus.Provisional,
            UNAuthorizationStatus.Ephemeral,
        }

    def request_permission(self, result):
        loop = self.interface.app.loop

        # iOS calls this on another thread.
        def permission_complete(granted: bool, error: objc_id) -> None:
            loop.call_soon_threadsafe(result.set_result, bool(granted))

        self.native.requestAuthorizationWithOptions(
            UNAuthorizationOptions.Alert | UNAuthorizationOptions.Sound,
            completionHandler=Block(permission_complete, None, bool, objc_id),
        )

    def has_alarm_permission(self):
        return self.alarm_kit is not None and self.alarm_kit.isAuthorized()

    def request_alarm_permission(self, result):
        if self.alarm_kit is None:
            result.set_result(False)
            return

        loop = self.interface.app.loop

        # AlarmKit calls this on another thread.
        def permission_complete(granted: bool) -> None:
            loop.call_soon_threadsafe(result.set_result, bool(granted))

        self.alarm_kit.requestAuthorization(Block(permission_complete, None, bool))
