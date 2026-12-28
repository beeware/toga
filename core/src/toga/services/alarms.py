from __future__ import annotations

import asyncio
import inspect
import json
import sys
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from importlib import import_module
from typing import TYPE_CHECKING, Any, Protocol

from toga.constants import AlarmDelivery, NotificationLevel
from toga.handlers import PermissionResult, ask_on_first_use, wrapped_handler
from toga.platform import get_factory

if TYPE_CHECKING:
    from toga.app import App

# The format version of the saved alarms file. Android's native receivers also read
# this file, so a change to the format needs a matching change there.
FILE_VERSION = 1

# The longest the in-app timer waits, in seconds, before checking the wall clock
# again, so that sleep or a clock change can't make an alarm fire late.
MAX_TIMER_DELAY = 60


def _now() -> datetime:
    return datetime.now(UTC)


def _find_function(module: str, qualname: str) -> Any:
    """Look up a function by module and qualified name, or return None."""
    try:
        found = import_module(module)
        for name in qualname.split("."):
            found = getattr(found, name)
    except (ImportError, AttributeError):
        return None
    return found


@dataclass(frozen=True)
class Notification:
    """A notification to show to the user.

    A notification is an immutable value. Give one to
    [`Alarms.schedule()`][toga.services.alarms.Alarms.schedule] to show it when the
    alarm comes due.
    """

    title: str
    """The notification's title."""

    body: str | None = None
    """The text shown below the title."""

    level: NotificationLevel = field(default=NotificationLevel.NORMAL, kw_only=True)
    """How strongly the notification gets the user's attention. If the platform can't
    show the notification at this level, or the app doesn't have permission to, the
    notification uses the highest level available."""


class OnAlarmHandler(Protocol):
    def __call__(
        self, service: Alarms, alarm: Alarm, *, delivery: AlarmDelivery, **kwargs: Any
    ) -> object:
        """A handler to invoke when an alarm comes due.

        :param service: The alarms service that the alarm belongs to.
        :param alarm: The alarm that came due.
        :param delivery: How the alarm reached the handler.
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


class Alarm:
    """An alarm that has been scheduled.

    Alarms are created by
    [`Alarms.schedule()`][toga.services.alarms.Alarms.schedule]; don't create them
    directly.
    """

    def __init__(
        self,
        id: str,
        time: datetime,
        data: Any,
        notification: Notification | None,
        handler: dict[str, str] | None,
    ):
        self._id = id
        self._time = time
        self._data = data
        self._notification = notification
        # A reference to the handler that can be saved, or None for App.on_alarm.
        self._handler = handler
        # Whether the alarm's handler is running.
        self._delivering = False

    def __repr__(self) -> str:
        return f"<Alarm {self.id!r} at {self.time.isoformat()}>"

    @property
    def id(self) -> str:
        """The alarm's ID."""
        return self._id

    @property
    def time(self) -> datetime:
        """The moment the alarm comes due, as a timezone-aware datetime in UTC."""
        return self._time

    @property
    def data(self) -> Any:
        """The data given when the alarm was scheduled.

        This is the value after a round trip through JSON, so, for example, a tuple
        comes back as a list.
        """
        return self._data

    @property
    def notification(self) -> Notification | None:
        """The notification shown when the alarm comes due, if any."""
        return self._notification

    def _to_json(self) -> dict[str, Any]:
        notification = self.notification
        return {
            "id": self.id,
            "time": self.time.timestamp(),
            "data": self.data,
            "notification": (
                None
                if notification is None
                else {
                    "title": notification.title,
                    "body": notification.body,
                    "level": notification.level.name,
                }
            ),
            "handler": self._handler,
            "delivering": self._delivering,
        }

    @classmethod
    def _from_json(cls, saved: dict[str, Any]) -> Alarm:
        notification = saved["notification"]
        return cls(
            id=saved["id"],
            time=datetime.fromtimestamp(saved["time"], UTC),
            data=saved["data"],
            notification=(
                None
                if notification is None
                else Notification(
                    notification["title"],
                    notification["body"],
                    level=NotificationLevel[notification["level"]],
                )
            ),
            handler=saved["handler"],
        )


class Alarms:
    def __init__(self, app: App):
        # Look up the backend first, so a platform without alarms raises
        # NotImplementedError before anything on disk is touched.
        impl_class = get_factory().Alarms

        self._app = app
        self._path = app.paths.data / "toga" / "alarms.json"
        self._alarms: dict[str, Alarm] = {}
        # Whether Toga has already asked for each permission.
        self._asked = {"notification": False, "alarm": False}
        # Whether the saved file couldn't be read, so Toga started with no alarms.
        self._recovered = False
        self._load()

        # Alarms that come due after this moment are delivered ON_TIME; those that
        # were already due are delivered MISSED. It moves forward each time the app
        # comes back from the background.
        self._cutoff = _now()
        self._in_background = False
        self._timer: asyncio.TimerHandle | None = None
        # Notification taps waiting to be delivered.
        self._taps: list[str] = []
        self._reconciling: asyncio.Task | None = None
        self._prompting: asyncio.Task | None = None

        self._impl = impl_class(self)
        self._arm()

    @property
    def app(self) -> App:
        """The app with which the alarms are associated."""
        return self._app

    ######################################################################
    # Pending alarms
    ######################################################################

    def _pending(self) -> list[Alarm]:
        """The alarms whose handlers haven't started, soonest first."""
        return sorted(
            (alarm for alarm in self._alarms.values() if not alarm._delivering),
            key=lambda alarm: alarm.time,
        )

    def __iter__(self) -> Iterator[Alarm]:
        return iter(self._pending())

    def __len__(self) -> int:
        return len(self._pending())

    def __contains__(self, id: object) -> bool:
        alarm = self._alarms.get(id)
        return alarm is not None and not alarm._delivering

    def __getitem__(self, id: str) -> Alarm:
        if id in self:
            return self._alarms[id]
        raise KeyError(id)

    ######################################################################
    # Scheduling
    ######################################################################

    def schedule(
        self,
        when: datetime | timedelta,
        *,
        on_alarm: OnAlarmHandler | None = None,
        id: str | None = None,
        data: Any = None,
        notification: Notification | None = None,
    ) -> Alarm:
        """Schedule an alarm.

        If the alarm has a notification, the notification is shown when the alarm
        comes due, whether or not the app is in the foreground. If the app doesn't
        have permission to show notifications yet, and hasn't asked for it before,
        scheduling the alarm starts the platform's permission prompt and returns
        immediately. If the user refuses, only the notification is dropped; the
        handler is still called.

        :param when: When the alarm comes due. A `timedelta` means that long from
            now. A `datetime` means that moment; a naive `datetime` is local time. It
            must be in the future.
        :param on_alarm: The handler to call when the alarm comes due. It must be a
            method of the app, or a module-level function, so it can be found again
            after the app restarts. Defaults to [`App.on_alarm`][toga.App.on_alarm].
        :param id: An ID for the alarm. Defaults to a random UUID. Scheduling an alarm
            with the ID of a pending alarm replaces that alarm.
        :param data: Data to pass to the handler, as [`Alarm.data`][toga.Alarm.data].
            It must be JSON-serializable.
        :param notification: The notification to show when the alarm comes due.
        :returns: The scheduled alarm.
        :raises ValueError: If `when` isn't in the future.
        :raises TypeError: If `when` isn't a `datetime` or `timedelta`, `on_alarm`
            isn't a method of the app or a module-level function, or `data` isn't
            JSON-serializable.
        """
        now = _now()
        if isinstance(when, timedelta):
            time = now + when
        elif isinstance(when, datetime):
            time = when.astimezone(UTC)
        elif isinstance(when, date):
            raise TypeError("An alarm needs a datetime, not a date.")
        else:
            raise TypeError(f"An alarm needs a datetime or timedelta, not {when!r}.")
        if time <= now:
            raise ValueError("An alarm must be in the future.")

        alarm = Alarm(
            id=str(uuid.uuid4()) if id is None else str(id),
            time=time,
            data=json.loads(json.dumps(data)),
            notification=notification,
            handler=self._handler_reference(on_alarm),
        )

        if alarm.id in self._alarms:
            self._impl.cancel(alarm.id)
        self._alarms[alarm.id] = alarm
        self._save()
        self._arm()

        if self._prompting is None and self._needs_prompt(notification):
            self._prompting = asyncio.ensure_future(self._ask_on_first_use())
        if self._prompting is None:
            self._impl.schedule(alarm)
        # Otherwise, the alarm is registered once the user answers the prompt.

        return alarm

    def cancel(self, alarm_or_id: Alarm | str) -> None:
        """Cancel a pending alarm.

        Cancelling an alarm whose handler is already running has no effect on that
        handler. Cancelling an unknown ID does nothing.

        :param alarm_or_id: The alarm, or its ID.
        """
        id = alarm_or_id.id if isinstance(alarm_or_id, Alarm) else alarm_or_id
        if self._alarms.pop(id, None) is not None:
            self._impl.cancel(id)
            self._save()
            self._arm()

    def clear(self) -> None:
        """Cancel every pending alarm."""
        for id in list(self._alarms):
            self.cancel(id)

    def stop_ringing(self) -> None:
        """Stop any alarms that are ringing, and remove their notifications.

        An [`ALARM`][toga.constants.NotificationLevel.ALARM] notification rings until
        the user answers it. Call this when they answer it in the app instead, for
        example with a button in the app's window. If nothing is ringing, this does
        nothing.
        """
        self._impl.stop_ringing()

    def _handler_reference(self, handler: OnAlarmHandler | None) -> dict | None:
        """Make a reference to a handler that can be saved and looked up again after
        the app restarts."""
        if handler is None or handler == self.app.on_alarm:
            return None
        if (
            inspect.ismethod(handler)
            and handler.__self__ is self.app
            and getattr(self.app, handler.__name__, None) == handler
        ):
            return {"method": handler.__name__}
        if inspect.isfunction(handler):
            module, qualname = handler.__module__, handler.__qualname__
            if _find_function(module, qualname) is handler:
                return {"module": module, "qualname": qualname}
        raise TypeError(
            f"An alarm handler must be a method of the app or a module-level "
            f"function, not {handler!r}."
        )

    def _handler(self, alarm: Alarm) -> OnAlarmHandler:
        """Find an alarm's handler."""
        reference = alarm._handler
        if reference is None:
            return self.app.on_alarm
        if "method" in reference:
            name = f"app.{reference['method']}"
            handler = getattr(self.app, reference["method"], None)
        else:
            name = f"{reference['module']}.{reference['qualname']}"
            handler = _find_function(reference["module"], reference["qualname"])
        if handler is None:
            print(
                f"WARNING: The handler {name} for alarm {alarm.id!r} couldn't be "
                f"found; using App.on_alarm instead.",
                file=sys.stderr,
            )
            return self.app.on_alarm
        return handler

    ######################################################################
    # Saved alarms
    ######################################################################

    def _load(self) -> None:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            if saved["version"] != FILE_VERSION:
                raise ValueError(f"unknown version {saved['version']!r}")
            asked = {key: bool(saved["asked"][key]) for key in self._asked}
            alarms = [Alarm._from_json(alarm) for alarm in saved["alarms"]]
        except FileNotFoundError:
            pass
        except Exception as exc:
            unreadable = self._path.with_name("alarms-unreadable.json")
            self._path.replace(unreadable)
            print(
                f"WARNING: Toga couldn't read its saved alarms ({exc}). The file "
                f"has been moved to {unreadable}.",
                file=sys.stderr,
            )
            self._recovered = True
        else:
            self._asked = asked
            self._alarms = {alarm.id: alarm for alarm in alarms}

    def _save(self) -> None:
        saved = {
            "version": FILE_VERSION,
            "asked": self._asked,
            "alarms": [alarm._to_json() for alarm in self._alarms.values()],
        }
        # Write to a temporary file, then rename it, so a crash can't leave a
        # partly written file.
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_name("alarms.json.tmp")
        temporary.write_text(json.dumps(saved), encoding="utf-8")
        temporary.replace(self._path)

    ######################################################################
    # Delivery
    ######################################################################

    def _arm(self) -> None:
        """Set the in-app timer for the next alarm to come due."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

        upcoming = [alarm for alarm in self._pending() if alarm.time > self._cutoff]
        if upcoming and not self._in_background:
            delay = (upcoming[0].time - _now()).total_seconds()
            self._timer = self.app.loop.call_later(
                min(max(delay, 0), MAX_TIMER_DELAY), self._tick
            )

    def _tick(self) -> None:
        """Deliver the alarms that have come due since the timer was set."""
        self._timer = None
        now = _now()
        for alarm in self._pending():
            if self._cutoff < alarm.time <= now:
                asyncio.ensure_future(self._deliver(alarm, AlarmDelivery.ON_TIME))
        self._arm()

    def _deliver(self, alarm: Alarm, delivery: AlarmDelivery) -> Any:
        """Start delivering an alarm.

        The alarm is marked as delivering straight away, so it can't be delivered
        twice. Returns a coroutine that calls the handler, and removes the alarm once
        the handler has finished.
        """
        alarm._delivering = True
        self._save()
        if delivery == AlarmDelivery.MISSED:
            # The platform may still be holding a late notification for this alarm.
            self._impl.cancel(alarm.id)
        return self._call_handler(alarm, delivery)

    async def _call_handler(self, alarm: Alarm, delivery: AlarmDelivery) -> None:
        try:
            result = wrapped_handler(self, self._handler(alarm))(
                alarm=alarm, delivery=delivery
            )
            if inspect.isawaitable(result):
                await result
        finally:
            # The handler may have scheduled a new alarm with the same ID; only remove
            # the alarm that was delivered.
            if self._alarms.get(alarm.id) is alarm:
                del self._alarms[alarm.id]
            self._save()

    def _request_reconcile(self) -> None:
        if self._reconciling is None:
            self._reconciling = asyncio.ensure_future(self._reconcile())
        # Otherwise, the reconciliation that's running picks up the new state.

    async def _reconcile(self) -> None:
        """Deliver notification taps, then alarms that were missed, one at a time,
        then set the timer for the alarms still to come."""
        try:
            while True:
                if self._taps:
                    alarm = self._alarms.get(self._taps.pop(0))
                    # A tap for an alarm that's been delivered, cancelled or replaced
                    # just brings the app to the front.
                    if (
                        alarm is not None
                        and not alarm._delivering
                        and alarm.time <= _now()
                    ):
                        await self._deliver(alarm, AlarmDelivery.ACTIVATED)
                    continue

                missed = [a for a in self._pending() if a.time <= self._cutoff]
                if not missed:
                    break
                await self._deliver(missed[0], AlarmDelivery.MISSED)
        finally:
            self._reconciling = None
        self._arm()

    ######################################################################
    # Backend callbacks
    ######################################################################

    def _became_active(self) -> None:
        """The app has come to the foreground."""
        if self._in_background:
            self._in_background = False
            self._cutoff = _now()
        self._request_reconcile()

    def _entered_background(self) -> None:
        """The app has gone to the background, and can't run code until it next
        becomes active."""
        self._in_background = True
        self._arm()

    def _activated(self, id: str) -> None:
        """The user tapped the notification for an alarm."""
        self._taps.append(id)
        self._request_reconcile()

    def _fired(self, id: str) -> None:
        """The platform reports that an alarm has come due while the app is running."""
        alarm = self._alarms.get(id)
        if (
            alarm is not None
            and not alarm._delivering
            and not self._in_background
            and alarm.time > self._cutoff
        ):
            asyncio.ensure_future(self._deliver(alarm, AlarmDelivery.ON_TIME))

    def _notification_level(self, notification: Notification) -> NotificationLevel:
        """The level to show a notification at, given what the platform supports and
        the app's permissions."""
        level = notification.level
        if level == NotificationLevel.ALARM and not self.has_alarm_permission:
            level = NotificationLevel.TIME_SENSITIVE
        return min(level, self._impl.max_level, key=lambda level: level.value)

    ######################################################################
    # Permissions
    ######################################################################

    @property
    def has_permission(self) -> bool:
        """Does the app have permission to show notifications?

        You don't need to ask for permission before scheduling an alarm: Toga asks
        the first time an alarm with a notification is scheduled.
        """
        return self._impl.has_permission()

    def request_permission(self) -> PermissionResult:
        """Request permission to show notifications.

        You only need this to ask up front, for example after explaining why the app
        needs notifications; Toga otherwise asks the first time an alarm with a
        notification is scheduled. If permission has already been granted, this
        returns without prompting the user.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of requesting permissions, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :returns: An asynchronous result; when awaited, returns True if the app has
            permission to show notifications; False otherwise.
        """
        result = PermissionResult()
        if self.has_permission:
            result.set_result(True)
        else:
            self._mark_asked("notification")
            self._impl.request_permission(result)
        return result

    @property
    def has_alarm_permission(self) -> bool:
        """Does the app have permission to show notifications at the
        [`ALARM`][toga.constants.NotificationLevel.ALARM] level?

        This is always False on platforms that can't show them.
        """
        return self.has_permission and self._impl.has_alarm_permission()

    def request_alarm_permission(self) -> PermissionResult:
        """Request permission to show notifications at the
        [`ALARM`][toga.constants.NotificationLevel.ALARM] level.

        This asks for permission to show notifications first, if the app doesn't
        have it. If permission has already been granted, this returns without
        prompting the user.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of requesting permissions, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :returns: An asynchronous result; when awaited, returns True if the app has
            permission to show notifications at the `ALARM` level; False otherwise.
        """
        result = PermissionResult()

        def notification_answered(future: asyncio.Future) -> None:
            if not future.result():
                result.set_result(False)
            elif self.has_alarm_permission:
                result.set_result(True)
            else:
                self._mark_asked("alarm")
                self._impl.request_alarm_permission(result)

        self.request_permission().future.add_done_callback(notification_answered)
        return result

    def _mark_asked(self, permission: str) -> None:
        self._asked[permission] = True
        self._save()

    def _needs_prompt(self, notification: Notification | None) -> bool:
        """Does showing this notification need a permission Toga hasn't asked for?"""
        if notification is None:
            return False
        if not self.has_permission:
            return not self._asked["notification"]
        return (
            notification.level == NotificationLevel.ALARM
            and not self.has_alarm_permission
            and not self._asked["alarm"]
        )

    async def _ask_on_first_use(self) -> None:
        """Ask for the permissions pending alarms need, then register them all."""
        try:
            while notification := next(
                (
                    alarm.notification
                    for alarm in self._alarms.values()
                    if self._needs_prompt(alarm.notification)
                ),
                None,
            ):
                if (
                    await ask_on_first_use(
                        self.has_permission,
                        self._asked["notification"],
                        self.request_permission,
                    )
                    and notification.level == NotificationLevel.ALARM
                ):
                    await ask_on_first_use(
                        self.has_alarm_permission,
                        self._asked["alarm"],
                        self.request_alarm_permission,
                    )
        finally:
            self._prompting = None

        for alarm in self._pending():
            self._impl.schedule(alarm)
