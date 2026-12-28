from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from toga.constants import PushDelivery
from toga.handlers import AsyncResult, ask_on_first_use, wrapped_handler
from toga.platform import get_factory
from toga.services.alarms import Notification

if TYPE_CHECKING:
    from toga.app import App


class RegistrationResult(AsyncResult):
    RESULT_TYPE = "push registration"


@dataclass(frozen=True)
class PushMessage:
    """A push message, sent to the app by its server."""

    notification: Notification | None = None
    """The notification shown for the message, if it had one."""

    data: dict[str, Any] = field(default_factory=dict)
    """The data sent with the message."""


class OnPushHandler(Protocol):
    def __call__(
        self,
        service: Push,
        message: PushMessage,
        *,
        delivery: PushDelivery,
        **kwargs: Any,
    ) -> object:
        """A handler to invoke when a push message reaches the app.

        :param service: The push service that received the message.
        :param message: The push message.
        :param delivery: How the message reached the app.
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


class Push:
    def __init__(self, app: App):
        impl_class = get_factory().Push

        self._app = app
        self._token: str | None = None
        # Calls to register() waiting for the platform to answer.
        self._registering: list[RegistrationResult] = []

        self._impl = impl_class(self)

    @property
    def app(self) -> App:
        """The app with which push messages are associated."""
        return self._app

    @property
    def token(self) -> str | None:
        """The token from the most recent successful registration, or None if the app
        hasn't registered since it started."""
        return self._token

    def register(self) -> RegistrationResult:
        """Register the app to receive push messages.

        Send the token this returns to your server, which uses it to send messages to
        this app on this device. Call this every time the app starts, because the
        token can change.

        If the app doesn't have permission to show notifications, and hasn't asked
        for it before, this asks first. If the user refuses, the app is still
        registered, and messages still reach
        [`App.on_push`][toga.App.on_push] while the app is in the foreground, but no
        notifications are shown.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of registering, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :returns: An asynchronous result; when awaited, returns the token, as a
            string.
        :raises RuntimeError: If the platform couldn't register the app.
        """
        result = RegistrationResult()
        self._registering.append(result)

        # Notification permission is shared with alarms.
        alarms = self.app.alarms
        ask_on_first_use(
            alarms.has_permission,
            alarms._asked["notification"],
            alarms.request_permission,
        ).future.add_done_callback(lambda future: self._impl.register())
        return result

    ######################################################################
    # Backend callbacks
    ######################################################################

    def _registered(self, token: str) -> None:
        """The platform has registered the app, or has given it a new token."""
        self._token = token
        for result in self._registering:
            result.set_result(token)
        self._registering.clear()

    def _registration_failed(self, exc: Exception) -> None:
        """The platform couldn't register the app."""
        for result in self._registering:
            result.set_exception(exc)
        self._registering.clear()

    def _received(self, message: PushMessage, delivery: PushDelivery) -> None:
        """A push message has reached the app."""
        wrapped_handler(self, self.app.on_push)(message=message, delivery=delivery)
