import asyncio
import json
import uuid
from datetime import UTC, date, datetime, timedelta, timezone
from functools import partial
from types import MethodType

import pytest

import toga
from toga.constants import AlarmDelivery, NotificationLevel
from toga.platform import get_factory
from toga.services import alarms as toga_alarms
from toga_dummy.utils import (
    EventLog,
    assert_action_not_performed,
    assert_action_performed,
    assert_action_performed_with,
)

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=UTC)

# Calls made to the handlers below, as (handler, alarm ID, delivery).
calls = []


def module_handler(service, alarm, *, delivery, **kwargs):
    calls.append(("module", alarm.id, delivery))


async def async_module_handler(service, alarm, *, delivery, **kwargs):
    calls.append(("async start", alarm.id, delivery))
    for _ in range(3):
        await asyncio.sleep(0)
    calls.append(("async end", alarm.id, delivery))


# Set by a test to hold gated_handler until the test lets it finish.
gate = None


async def gated_handler(service, alarm, *, delivery, **kwargs):
    calls.append(("gated start", alarm.id, delivery))
    await gate.wait()
    calls.append(("gated end", alarm.id, delivery))


def failing_handler(service, alarm, *, delivery, **kwargs):
    raise RuntimeError("Sync handler failed")


async def async_failing_handler(service, alarm, *, delivery, **kwargs):
    raise RuntimeError("Async handler failed")


def rescheduling_handler(service, alarm, *, delivery, **kwargs):
    service.schedule(timedelta(minutes=1), id=alarm.id)


def app_handler(app, service, alarm, *, delivery, **kwargs):
    calls.append(("app", alarm.id, delivery))


def make_closure():
    def closure(service, alarm, *, delivery, **kwargs):
        pass  # pragma: no cover

    return closure


@pytest.fixture(autouse=True)
def reset_calls():
    calls.clear()


@pytest.fixture
def clock(monkeypatch):
    """A wall clock that only moves when a test advances it."""

    class Clock:
        now = NOW

        def advance(self, **kwargs):
            self.now += timedelta(**kwargs)

    clock = Clock()
    monkeypatch.setattr(toga_alarms, "_now", lambda: clock.now)
    return clock


@pytest.fixture
def alarms(app, clock):
    # A handler that's a method of the app.
    app.app_handler = MethodType(app_handler, app)
    # Grant notification permission, so alarms register straight away.
    app.alarms._impl._has_permission = 1
    yield app.alarms
    # Stop the in-app timer
    app.alarms._entered_background()


async def settle():
    """Let pending deliveries run to completion."""
    for _ in range(20):
        await asyncio.sleep(0)


def relaunch(app):
    """Simulate the app being closed and started again."""
    app.alarms._entered_background()
    del app._alarms
    EventLog.reset()


def saved(app):
    path = app.paths.data / "toga/alarms.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_no_alarms(monkeypatch, app):
    """If the platform doesn't implement alarms, accessing them raises an exception,
    without touching the saved alarms."""
    factory = get_factory()
    monkeypatch.delattr(factory, "Alarms", raising=False)
    monkeypatch.delitem(factory._entrypoints, "Alarms")

    with pytest.raises(NotImplementedError):
        _ = app.alarms

    assert not (app.paths.data / "toga").exists()


@pytest.mark.parametrize(
    "when, expected",
    [
        (timedelta(minutes=5), NOW + timedelta(minutes=5)),
        (
            datetime(2030, 1, 1, 14, 0, tzinfo=timezone(timedelta(hours=1))),
            datetime(2030, 1, 1, 13, 0, tzinfo=UTC),
        ),
        # A naive datetime is local time.
        (
            datetime(2030, 1, 2, 9, 0),
            datetime(2030, 1, 2, 9, 0).astimezone(UTC),
        ),
    ],
)
def test_schedule(app, alarms, when, expected):
    """An alarm can be scheduled for a moment, or after a delay."""
    notification = toga.Notification("Tea", "Your tea is ready.")
    alarm = alarms.schedule(
        when, on_alarm=app.app_handler, data=(1, "two"), notification=notification
    )

    assert alarm.time == expected
    assert alarm.time.tzinfo == UTC
    uuid.UUID(alarm.id)
    assert alarm.data == [1, "two"]
    assert alarm.notification == notification
    assert notification.level == NotificationLevel.NORMAL
    assert repr(alarm) == f"<Alarm {alarm.id!r} at {expected.isoformat()}>"

    assert list(alarms) == [alarm]
    assert len(alarms) == 1
    assert alarm.id in alarms
    assert alarms[alarm.id] is alarm
    assert_action_performed_with(alarms, "schedule", alarm=alarm)

    assert saved(app) == {
        "version": 1,
        "asked": {"notification": False, "alarm": False},
        "alarms": [
            {
                "id": alarm.id,
                "time": expected.timestamp(),
                "data": [1, "two"],
                "notification": {
                    "title": "Tea",
                    "body": "Your tea is ready.",
                    "level": "NORMAL",
                },
                "handler": {"method": "app_handler"},
                "delivering": False,
            }
        ],
    }


def test_order_and_replace(app, alarms):
    """Alarms are listed soonest first, and scheduling an alarm with an ID that's in
    use replaces that alarm."""
    later = alarms.schedule(timedelta(minutes=10), id="later")
    sooner = alarms.schedule(timedelta(minutes=5), id="sooner")
    assert list(alarms) == [sooner, later]

    replacement = alarms.schedule(timedelta(minutes=1), id="later")
    assert list(alarms) == [replacement, sooner]
    assert alarms["later"] is replacement
    assert_action_performed_with(alarms, "cancel", id="later")
    assert alarms._impl.registered["later"] is replacement


@pytest.mark.parametrize(
    "kwargs, exception, message",
    [
        ({"when": timedelta(0)}, ValueError, r"must be in the future"),
        ({"when": timedelta(seconds=-1)}, ValueError, r"must be in the future"),
        ({"when": NOW}, ValueError, r"must be in the future"),
        ({"when": date(2030, 1, 2)}, TypeError, r"not a date"),
        ({"when": "tomorrow"}, TypeError, r"datetime or timedelta"),
        ({"data": object()}, TypeError, r"JSON serializable"),
        ({"on_alarm": lambda service, **kwargs: None}, TypeError, r"module-level"),
        ({"on_alarm": make_closure()}, TypeError, r"module-level"),
        ({"on_alarm": partial(module_handler)}, TypeError, r"module-level"),
        # A method of something other than the app
        ({"on_alarm": "window method"}, TypeError, r"module-level"),
        # A method bound to the app, but not reachable by its name
        ({"on_alarm": "unreachable method"}, TypeError, r"module-level"),
    ],
)
def test_schedule_invalid(app, alarms, kwargs, exception, message):
    """Invalid alarms are rejected without being scheduled."""
    handlers = {
        "window method": app.main_window.show,
        "unreachable method": MethodType(module_handler, app),
    }
    if kwargs.get("on_alarm") in handlers:
        kwargs["on_alarm"] = handlers[kwargs["on_alarm"]]

    with pytest.raises(exception, match=message):
        alarms.schedule(**{"when": timedelta(minutes=1), **kwargs})

    assert len(alarms) == 0
    assert_action_not_performed(alarms, "schedule")


def test_cancel_and_clear(app, alarms):
    """Alarms can be cancelled individually, or all at once."""
    first = alarms.schedule(timedelta(minutes=1), id="first")
    alarms.schedule(timedelta(minutes=2), id="second")
    alarms.schedule(timedelta(minutes=3), id="third")
    alarms.schedule(timedelta(minutes=4), id="fourth")

    # By alarm, or by ID
    alarms.cancel(first)
    alarms.cancel("second")
    assert [alarm.id for alarm in alarms] == ["third", "fourth"]
    assert_action_performed_with(alarms, "cancel", id="first")
    assert_action_performed_with(alarms, "cancel", id="second")

    # An unknown ID does nothing.
    EventLog.reset()
    alarms.cancel("unknown")
    assert_action_not_performed(alarms, "cancel")

    alarms.clear()
    assert len(alarms) == 0
    assert alarms._impl.registered == {}
    assert saved(app)["alarms"] == []
    with pytest.raises(KeyError):
        alarms["third"]


def test_stop_ringing(app, alarms):
    """The app can stop alarms that are ringing."""
    alarms.stop_ringing()
    assert_action_performed(alarms, "stop ringing")


def test_timer(app, alarms, clock):
    """The in-app timer checks the clock at least once a minute."""

    def timer_delay():
        return alarms._timer.when() - app.loop.time()

    assert alarms._timer is None

    alarms.schedule(timedelta(minutes=5), id="tea")
    assert timer_delay() == pytest.approx(toga_alarms.MAX_TIMER_DELAY, abs=1)

    # A tick before the alarm is due delivers nothing, and sets the timer again.
    clock.advance(minutes=4, seconds=30)
    alarms._tick()
    assert timer_delay() == pytest.approx(30, abs=1)
    assert "tea" in alarms


@pytest.mark.parametrize(
    "on_alarm, expected",
    [
        ("app_handler", [("app", "tea", AlarmDelivery.ON_TIME)]),
        (module_handler, [("module", "tea", AlarmDelivery.ON_TIME)]),
        (
            async_module_handler,
            [
                ("async start", "tea", AlarmDelivery.ON_TIME),
                ("async end", "tea", AlarmDelivery.ON_TIME),
            ],
        ),
    ],
)
async def test_on_time(app, alarms, clock, on_alarm, expected):
    """An alarm that comes due while the app is running is delivered to its handler
    on time, and removed."""
    if on_alarm == "app_handler":
        on_alarm = app.app_handler
    alarms.schedule(timedelta(minutes=5), id="tea", on_alarm=on_alarm)

    clock.advance(minutes=5)
    alarms._tick()
    await settle()

    assert calls == expected
    assert len(alarms) == 0
    assert saved(app)["alarms"] == []


async def test_default_handler(app, alarms, clock, capsys):
    """An alarm without a handler goes to App.on_alarm, which logs it."""
    alarms.schedule(timedelta(minutes=5), id="tea", on_alarm=app.on_alarm)
    assert alarms["tea"]._handler is None

    clock.advance(minutes=5)
    alarms._tick()
    await settle()

    assert "Alarm 'tea' delivered (ON_TIME)" in capsys.readouterr().out


async def test_constructor_handler(monkeypatch, tmp_path, clock):
    """App.on_alarm can be set in the App constructor."""
    monkeypatch.setenv("TOGA_DUMMY_HOME", str(tmp_path))
    app = toga.App(
        "Test App",
        "org.beeware.toga.test-app",
        startup=lambda app: toga.Box(),
        on_alarm=module_handler,
    )
    app.alarms._impl._has_permission = 1
    app.alarms.schedule(timedelta(minutes=5), id="tea")
    assert app.alarms["tea"]._handler is None

    clock.advance(minutes=5)
    app.alarms._tick()
    await settle()

    assert calls == [("module", "tea", AlarmDelivery.ON_TIME)]


@pytest.mark.parametrize("handler", [failing_handler, async_failing_handler])
async def test_failing_handler(app, alarms, clock, capsys, handler):
    """An alarm whose handler raises an exception is still removed."""
    alarms.schedule(timedelta(minutes=5), id="tea", on_alarm=handler)

    clock.advance(minutes=5)
    alarms._tick()
    await settle()

    assert "handler failed" in capsys.readouterr().err
    assert len(alarms) == 0


async def test_during_delivery(app, alarms, clock):
    """While its handler runs, an alarm isn't pending; a handler can schedule a new
    alarm with its own ID; and cancelling the alarm doesn't affect the handler."""
    global gate
    gate = asyncio.Event()
    alarms.schedule(timedelta(minutes=5), id="slow", on_alarm=gated_handler)
    alarms.schedule(timedelta(minutes=5), id="again", on_alarm=rescheduling_handler)

    clock.advance(minutes=5)
    alarms._tick()
    await settle()
    assert calls == [("gated start", "slow", AlarmDelivery.ON_TIME)]
    assert "slow" not in alarms
    assert alarms._alarms["slow"]._delivering
    assert saved(app)["alarms"][0]["delivering"]

    alarms.cancel("slow")
    gate.set()
    await settle()

    assert calls[-1] == ("gated end", "slow", AlarmDelivery.ON_TIME)
    assert [alarm.id for alarm in alarms] == ["again"]
    assert alarms["again"].time == clock.now + timedelta(minutes=1)


async def test_missed(app, alarms, clock):
    """Alarms that came due while the app wasn't running are delivered as missed, one
    at a time, oldest first, when the app becomes active."""
    alarms.schedule(timedelta(minutes=2), id="second", on_alarm=module_handler)
    alarms.schedule(timedelta(minutes=1), id="first", on_alarm=async_module_handler)
    alarms.schedule(timedelta(minutes=10), id="future", on_alarm=module_handler)

    relaunch(app)
    clock.advance(minutes=5)
    app.alarms._impl.simulate_became_active()
    await settle()

    missed = AlarmDelivery.MISSED
    assert calls == [
        ("async start", "first", missed),
        ("async end", "first", missed),
        ("module", "second", missed),
    ]
    assert_action_performed_with(app.alarms, "cancel", id="first")
    assert_action_performed_with(app.alarms, "cancel", id="second")
    assert [alarm.id for alarm in app.alarms] == ["future"]
    assert app.alarms._timer is not None


async def test_activated(app, alarms, clock):
    """A notification tap is delivered as activated, before missed alarms."""
    for minutes, id in [(1, "first"), (2, "second"), (3, "third")]:
        alarms.schedule(timedelta(minutes=minutes), id=id, on_alarm=module_handler)

    relaunch(app)
    clock.advance(minutes=5)
    # A tap on the second alarm's notification relaunches the app.
    app.alarms._impl.simulate_tap("second")
    app.alarms._impl.simulate_became_active()
    await settle()

    assert calls == [
        ("module", "second", AlarmDelivery.ACTIVATED),
        ("module", "first", AlarmDelivery.MISSED),
        ("module", "third", AlarmDelivery.MISSED),
    ]

    # A tap for an alarm that's been delivered, or replaced by an alarm that isn't
    # due yet, runs no handler.
    alarms = app.alarms
    alarms.schedule(timedelta(minutes=1), id="first", on_alarm=module_handler)
    alarms._impl.simulate_tap("first")
    alarms._impl.simulate_tap("second")
    await settle()
    assert len(calls) == 3
    assert "first" in alarms


async def test_background(app, alarms, clock):
    """An alarm that comes due while the app is in the background is missed, even if
    the timer fires late."""
    alarms.schedule(timedelta(minutes=1), id="tea", on_alarm=module_handler)

    alarms._impl.simulate_entered_background()
    assert alarms._timer is None
    clock.advance(minutes=5)
    # A report from the platform while in the background is ignored.
    alarms._impl.simulate_fired("tea")
    await settle()
    assert calls == []

    alarms._impl.simulate_became_active()
    await settle()
    assert calls == [("module", "tea", AlarmDelivery.MISSED)]

    # Becoming active again while already active delivers nothing.
    alarms._impl.simulate_became_active()
    await settle()
    assert len(calls) == 1


async def test_fired(app, alarms, clock):
    """The platform can report that an alarm has come due."""
    alarms.schedule(timedelta(minutes=1), id="tea", on_alarm=module_handler)

    clock.advance(minutes=1)
    alarms._impl.simulate_fired("tea")
    alarms._impl.simulate_fired("tea")
    alarms._impl.simulate_fired("unknown")
    await settle()

    assert calls == [("module", "tea", AlarmDelivery.ON_TIME)]


@pytest.mark.parametrize(
    "reference, name",
    [
        ({"method": "renamed"}, "app.renamed"),
        ({"module": "tests.app.renamed", "qualname": "handler"}, "tests.app.renamed"),
    ],
)
async def test_missing_handler(app, alarms, clock, capsys, reference, name):
    """An alarm whose handler can't be found goes to App.on_alarm, with a warning."""
    alarms.schedule(timedelta(minutes=1), id="tea", on_alarm=module_handler)
    alarms["tea"]._handler = reference

    clock.advance(minutes=1)
    alarms._tick()
    await settle()

    output = capsys.readouterr()
    assert f"The handler {name}" in output.err
    assert "Alarm 'tea' delivered (ON_TIME)" in output.out


@pytest.mark.parametrize(
    "content",
    [
        "not JSON",
        json.dumps({"version": 2, "asked": {}, "alarms": []}),
        json.dumps({"version": 1}),
    ],
)
def test_unreadable(app, clock, capsys, content):
    """An unreadable saved file is moved aside, and Toga starts with no alarms."""
    path = app.paths.data / "toga/alarms.json"
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")

    assert len(app.alarms) == 0
    assert app.alarms._recovered
    assert "couldn't read its saved alarms" in capsys.readouterr().err
    unreadable = path.with_name("alarms-unreadable.json")
    assert unreadable.read_text(encoding="utf-8") == content
    assert not path.exists()


@pytest.mark.parametrize(
    "initial, granted, should_request",
    [(-1, True, True), (0, False, True), (1, True, False)],
)
async def test_request_permission(app, initial, granted, should_request):
    """An app can request permission to show notifications."""
    assert app.alarms.app == app
    app.alarms._impl._has_permission = initial

    assert await app.alarms.request_permission() == granted
    assert app.alarms.has_permission == granted
    assert app.alarms._asked["notification"] == should_request
    if should_request:
        assert_action_performed(app.alarms, "request permission")
    else:
        assert_action_not_performed(app.alarms, "request permission")


@pytest.mark.parametrize(
    "notification, alarm, granted, requests",
    [
        (-1, -1, True, ["request permission", "request alarm permission"]),
        (0, -1, False, ["request permission"]),
        (1, 0, False, ["request alarm permission"]),
        (1, 1, True, []),
    ],
)
async def test_request_alarm_permission(app, notification, alarm, granted, requests):
    """Requesting alarm permission asks for notification permission first."""
    app.alarms._impl._has_permission = notification
    app.alarms._impl._has_alarm_permission = alarm

    assert await app.alarms.request_alarm_permission() == granted
    assert app.alarms.has_alarm_permission == granted
    for action in ["request permission", "request alarm permission"]:
        if action in requests:
            assert_action_performed(app.alarms, action)
        else:
            assert_action_not_performed(app.alarms, action)


@pytest.mark.parametrize(
    "level, notification, alarm, requests",
    [
        (NotificationLevel.NORMAL, -1, -1, ["request permission"]),
        # A refusal still registers the alarm.
        (NotificationLevel.NORMAL, 0, -1, ["request permission"]),
        (
            NotificationLevel.ALARM,
            -1,
            -1,
            ["request permission", "request alarm permission"],
        ),
        (NotificationLevel.ALARM, 1, -1, ["request alarm permission"]),
        (NotificationLevel.ALARM, 0, -1, ["request permission"]),
    ],
)
async def test_ask_on_first_use(app, clock, level, notification, alarm, requests):
    """Scheduling an alarm with a notification asks for permission once, and
    registers the alarm when the user answers."""
    app.alarms._impl._has_permission = notification
    app.alarms._impl._has_alarm_permission = alarm

    tea = app.alarms.schedule(
        timedelta(minutes=1), notification=toga.Notification("Tea", level=level)
    )
    # Registration waits for the user's answer.
    assert_action_not_performed(app.alarms, "schedule")
    # An alarm without a notification scheduled meanwhile waits too.
    plain = app.alarms.schedule(timedelta(minutes=2))
    await settle()

    assert app.alarms._impl.registered == {tea.id: tea, plain.id: plain}
    for action in ["request permission", "request alarm permission"]:
        if action in requests:
            assert_action_performed(app.alarms, action)
        else:
            assert_action_not_performed(app.alarms, action)

    # Toga doesn't ask again, even after the app restarts.
    answers = (app.alarms._impl._has_permission, app.alarms._impl._has_alarm_permission)
    relaunch(app)
    app.alarms._impl._has_permission, app.alarms._impl._has_alarm_permission = answers
    app.alarms.schedule(
        timedelta(minutes=3), notification=toga.Notification("Tea", level=level)
    )
    assert_action_performed(app.alarms, "schedule")
    assert_action_not_performed(app.alarms, "request permission")
    assert_action_not_performed(app.alarms, "request alarm permission")
    app.alarms._entered_background()


@pytest.mark.parametrize(
    "level, max_level, alarm_permission, expected",
    [
        (NotificationLevel.PASSIVE, NotificationLevel.ALARM, 1, "PASSIVE"),
        (NotificationLevel.ALARM, NotificationLevel.ALARM, 1, "ALARM"),
        (NotificationLevel.ALARM, NotificationLevel.ALARM, 0, "TIME_SENSITIVE"),
        (NotificationLevel.ALARM, NotificationLevel.NORMAL, 1, "NORMAL"),
        (NotificationLevel.TIME_SENSITIVE, NotificationLevel.NORMAL, 1, "NORMAL"),
    ],
)
def test_notification_level(app, level, max_level, alarm_permission, expected):
    """A notification falls back to the highest level available."""
    app.alarms._impl._has_permission = 1
    app.alarms._impl._has_alarm_permission = alarm_permission
    app.alarms._impl.max_level = max_level

    notification = toga.Notification("Tea", level=level)
    assert app.alarms._notification_level(notification).name == expected
