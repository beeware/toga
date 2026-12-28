from __future__ import annotations

import inspect
import warnings
from typing import TYPE_CHECKING, Any, Protocol

import toga
from toga.handlers import (
    AsyncResult,
    NativeHandler,
    PermissionResult,
    wrapped_handler,
)
from toga.platform import get_factory

if TYPE_CHECKING:
    from toga.app import App
    from toga.handlers import HandlerSyncT


class LocationResult(AsyncResult):
    RESULT_TYPE = "location"


class OnLocationChangeHandler(Protocol):
    def __call__(
        self,
        *,
        service: Location,
        position: toga.GeoPosition,
        location: toga.LatLng,
        altitude: float | None,
        **kwargs: Any,
    ) -> object:
        """A handler that will be invoked when the user's location changes.

        :param service: the location service that generated the update.
        :param position: The user's position, including the altitude and the accuracy
            of the measurement.
        :param location: **DEPRECATED** - use `position` instead. The user's location
            as (latitude, longitude).
        :param altitude: **DEPRECATED** - use `position.altitude` instead. The user's
            altitude in meters above mean sea level. Returns None if the altitude
            could not be determined.
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


######################################################################
# 2026-12: Backwards compatibility for < 0.6.0
######################################################################

DEPRECATED_ARGUMENTS = {"location", "altitude"}


def _handler_arguments(
    handler: object,
) -> tuple[set[str], bool]:
    """Determine the `on_change` arguments that a handler can accept.

    :returns: A tuple containing the names of the arguments that will be passed to the
        handler, and whether the handler explicitly declares a deprecated argument.
    """
    names = {"position"} | DEPRECATED_ARGUMENTS
    try:
        parameters = inspect.signature(handler).parameters
    except (ValueError, TypeError):
        # The handler can't be inspected; provide everything.
        return names, False

    deprecated = bool(DEPRECATED_ARGUMENTS & parameters.keys())
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        return names, deprecated

    return names & parameters.keys(), deprecated


def _location_arguments(names: set[str]) -> HandlerSyncT:
    """Generate a function that converts a `position` into the handler arguments."""

    def process_args(
        service: Location, *args: object, position: toga.GeoPosition, **kwargs: object
    ) -> tuple[tuple[object, ...], dict[str, object]]:
        available = {
            "position": position,
            "location": toga.LatLng(position.lat, position.lng),
            "altitude": position.altitude,
        }
        return args, {**kwargs, **{n: v for n, v in available.items() if n in names}}

    return process_args


######################################################################
# End backwards compatibility
######################################################################


class Location:
    def __init__(self, app: App):
        self.factory = get_factory()
        self._app = app
        self._impl = self.factory.Location(self)

        self.on_change = None

    @property
    def app(self) -> App:
        """The app with which the location service is associated"""
        return self._app

    @property
    def has_permission(self) -> bool:
        """Does the app have permission to use location services?

        If the platform requires the user to explicitly confirm permission, and
        the user has not yet given permission, this will return `False`.
        """
        return self._impl.has_permission()

    def request_permission(self) -> PermissionResult:
        """Request sufficient permissions to capture the user's location.

        If permission has already been granted, this will return without prompting the
        user.

        This method will only grant permission to access location services while the
        app is in the foreground. If you want your application to have permission to
        track location while the app is in the background, you must call this method,
        then make an *additional* permission request for background permissions using
        [`Location.request_background_permission()`][toga.hardware.location.Location.request_background_permission].

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of requesting permissions, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :returns: An asynchronous result; when awaited, returns True if the app has
            permission to capture the user's location; False otherwise.
        """
        result = PermissionResult()

        if has_permission := self.has_permission:
            result.set_result(has_permission)
        else:
            self._impl.request_permission(result)

        return result

    @property
    def has_background_permission(self) -> bool:
        """Does the app have permission to use location services in the background?

        If the platform requires the user to explicitly confirm permission, and the user
        has not yet given permission, this will return `False`.
        """
        return self._impl.has_background_permission()

    def request_background_permission(self) -> PermissionResult:
        """Request sufficient permissions to capture the user's location in the
        background.

        If permission has already been granted, this will return without prompting the
        user.

        Before requesting background permission, you must first request and receive
        foreground location permission using
        [`Location.request_permission`][toga.hardware.location.Location.request_permission].
        If you ask for background permission before receiving foreground location
        permission, a [`PermissionError`][] will be raised.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of requesting permissions, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :returns: An asynchronous result; when awaited, returns True if the app has
            permission to capture the user's location while running in the
            background; False otherwise.
        :raises PermissionError: If the app has not already requested and received
            permission to use location services.
        """
        result = PermissionResult()
        if not self.has_permission:
            result.set_exception(
                PermissionError(
                    "Cannot ask for background location permission "
                    "before confirming foreground location permission."
                )
            )
        elif self.has_background_permission:
            result.set_result(True)
        else:
            self._impl.request_background_permission(result)

        return result

    @property
    def on_change(self) -> OnLocationChangeHandler:
        """The handler to invoke when an update to the user's location is available."""
        return self._on_change

    @on_change.setter
    def on_change(self, handler: OnLocationChangeHandler) -> None:
        ######################################################################
        # 2026-12: Backwards compatibility for < 0.6.0
        ######################################################################
        process_args = None
        if handler is not None and not isinstance(handler, NativeHandler):
            names, deprecated = _handler_arguments(handler)
            if deprecated:
                warnings.warn(
                    "The `location` and `altitude` arguments of a location on_change "
                    "handler are deprecated. Use the `position` argument instead.",
                    DeprecationWarning,
                    stacklevel=2,
                )
            process_args = _location_arguments(names)
        ######################################################################
        # End backwards compatibility
        ######################################################################

        self._on_change = wrapped_handler(self, handler, process_args=process_args)

    def start_tracking(self) -> None:
        """Start monitoring the user's location for changes.

        An [`on_change`][toga.hardware.location.Location.on_change] callback will be
        generated when the user's location changes.

        :raises PermissionError: If the app has not requested and received permission to
            use location services.
        """
        if self.has_permission:
            self._impl.start_tracking()
        else:
            raise PermissionError(
                "App does not have permission to use location services"
            )

    def stop_tracking(self) -> None:
        """Stop monitoring the user's location.

        :raises PermissionError: If the app has not requested and received permission to
            use location services.
        """
        if self.has_permission:
            self._impl.stop_tracking()
        else:
            raise PermissionError(
                "App does not have permission to use location services"
            )

    def current_location(self) -> LocationResult:
        """Obtain the user's current location using the location service.

        If the app hasn't requested and received permission to use location services, a
        [`PermissionError`][] will be raised.

        **This is an asynchronous method**. If you call this method in a synchronous
        context, it will start the process of requesting the user's location, but will
        return *immediately*. The return value can be awaited in an asynchronous
        context, but cannot be used directly.

        If location tracking is enabled, and an
        [`on_change`][toga.hardware.location.Location.on_change] handler is installed,
        requesting the current location may also cause that handler to be invoked.

        :returns: An asynchronous result; when awaited, returns the current
            [`toga.GeoPosition`][] of the device.
        :raises PermissionError: If the app has not requested and received permission to
            use location services.
        """
        location = LocationResult()
        if self.has_permission:
            self._impl.current_location(location)
        else:
            location.set_exception(
                PermissionError("App does not have permission to use location services")
            )
        return location
