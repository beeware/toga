from unittest.mock import Mock

import pytest
from android.app import Activity
from android.content import Intent
from org.beeware.android import AlarmReceiver

import toga_android.services.alarms
from toga_android.app import NewIntentListener
from toga_android.services.alarms import (
    ALARM_ID_EXTRA,
    ANSWERED_EXTRA,
    POST_NOTIFICATIONS,
)

from ..hardware.hardware import HardwareProbe

EXACT_ALARM_SETTINGS = "android.settings.REQUEST_SCHEDULE_EXACT_ALARM"
FULL_SCREEN_SETTINGS = "android.settings.MANAGE_APP_USE_FULL_SCREEN_INTENT"


class AlarmsProbe(HardwareProbe):
    supports_alarm_level = True
    registers_plain_alarms = True
    max_pending = None
    removes_orphans = False

    def __init__(self, monkeypatch, app_probe):
        super().__init__(monkeypatch, app_probe)

        self.receiver = Mock()
        monkeypatch.setattr(
            toga_android.services.alarms, "AlarmReceiver", self.receiver
        )

        # The alarm permissions, and whether the user will grant them in Settings.
        self._exact_alarms = False
        self._full_screen = False
        self._alarm_answer = False

        impl = self.app.alarms._impl
        impl.alarm_manager = Mock(
            **{"canScheduleExactAlarms.side_effect": lambda: self._exact_alarms}
        )
        impl.notification_manager = Mock(
            **{"canUseFullScreenIntent.side_effect": lambda: self._full_screen}
        )
        self._mock_startActivityForResult.side_effect = self._start_activity

    def _start_activity(self, intent, code, *options):
        # The user returns from a Settings screen, having granted its permission if
        # they were going to.
        if self._alarm_answer:
            if intent.getAction() == EXACT_ALARM_SETTINGS:
                self._exact_alarms = True
            elif intent.getAction() == FULL_SCREEN_SETTINGS:
                self._full_screen = True
        self.app._impl._listener.onActivityResult(code, Activity.RESULT_CANCELED, None)

    def grant_permission(self):
        self._mock_permissions[POST_NOTIFICATIONS] = 1

    def allow_permission(self):
        self._mock_permissions[POST_NOTIFICATIONS] = -1

    def grant_alarm_permission(self):
        self._exact_alarms = True
        self._full_screen = True

    def allow_alarm_permission(self):
        self._alarm_answer = True

    def registered(self):
        """The alarms registered with AlarmReceiver, by ID."""
        registered = {}
        for name, args, _ in self.receiver.method_calls:
            if name == "schedule":
                _, id, time, title, body, level = args
                registered[id] = {
                    "time": time / 1000,
                    "title": title,
                    "body": body,
                    "level": level,
                }
            elif name == "cancel":
                registered.pop(args[1], None)
        return registered

    def tap(self, id):
        intent = Intent()
        intent.putExtra(ALARM_ID_EXTRA, id)
        ringing = self.registered()[id]["level"] == "ALARM"
        intent.putExtra(ANSWERED_EXTRA, ringing)
        NewIntentListener(self.app._impl).accept(intent)
        # The tap is only delivered once.
        assert intent.getStringExtra(ALARM_ID_EXTRA) is None
        # Answering an alarm stops it ringing.
        assert self.receiver.answer.called == ringing

    def assert_ringing_stopped(self):
        self.receiver.stopRinging.assert_called_once_with(self.app.alarms._impl.context)

    def fire(self, id):
        # Deliver the alarm the way AlarmManager does. An alarm without a title has
        # no notification to post.
        intent = Intent()
        intent.putExtra("id", id)
        AlarmReceiver().onReceive(self.app._impl.native, intent)

    def foreground_presentation(self):
        pytest.skip("Android shows notifications the same way in the foreground")
