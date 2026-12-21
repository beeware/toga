from toga.constants import NotificationLevel

from ..utils import LoggedObject


class Alarms(LoggedObject):
    def __init__(self, interface):
        super().__init__()
        self.interface = interface

        # The highest notification level the simulated platform supports.
        self.max_level = NotificationLevel.ALARM

        # -1: permission *could* be granted, but hasn't been
        # 0: permission has been denied, or can't be granted
        # 1: permission has been granted
        self._has_permission = -1
        self._has_alarm_permission = -1

        # The alarms registered with the simulated platform, by ID.
        self.registered = {}

    def schedule(self, alarm):
        self._action("schedule", alarm=alarm)
        self.registered[alarm.id] = alarm

    def cancel(self, id):
        self._action("cancel", id=id)
        self.registered.pop(id, None)

    def stop_ringing(self):
        self._action("stop ringing")

    def has_permission(self):
        self._action("has permission")
        return self._has_permission > 0

    def request_permission(self, result):
        self._action("request permission")
        self._has_permission = abs(self._has_permission)
        result.set_result(self._has_permission > 0)

    def has_alarm_permission(self):
        self._action("has alarm permission")
        return self._has_alarm_permission > 0

    def request_alarm_permission(self, result):
        self._action("request alarm permission")
        self._has_alarm_permission = abs(self._has_alarm_permission)
        result.set_result(self._has_alarm_permission > 0)

    ######################################################################
    # Simulated platform events
    ######################################################################

    def simulate_fired(self, id):
        """The platform reports an alarm coming due while the app is running."""
        self.interface._fired(id)

    def simulate_tap(self, id):
        """The user taps an alarm's notification."""
        self.interface._activated(id)

    def simulate_became_active(self):
        """The app comes to the foreground."""
        self.interface._became_active()

    def simulate_entered_background(self):
        """The app goes to the background, and can't run code."""
        self.interface._entered_background()
