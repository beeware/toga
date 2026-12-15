from __future__ import annotations

from toga import GeoPosition, LatLng

from ..utils import LoggedObject


class Location(LoggedObject):
    def __init__(self, interface):
        self.interface = interface

        # -1: permission *could* be granted, but hasn't been
        # 0: permission has been denied, or can't be granted
        # 1: permission has been granted
        self._has_permission = -1
        self._has_background_permission = -1
        self._location = LatLng(10.0, 20.0)
        self._altitude = 0

    def _next_location(self):
        self._action("get next location")
        self._location = LatLng(self._location.lat + 3, self._location.lng + 5)
        self._altitude = (self._altitude + 3) % 10

        return GeoPosition(
            self._location.lat,
            self._location.lng,
            altitude=self._altitude,
            horizontal_accuracy=10.0,
            vertical_accuracy=5.0,
        )

    def has_permission(self):
        self._action("has permission")
        return self._has_permission > 0

    def has_background_permission(self):
        self._action("has background permission")
        return self._has_background_permission > 0

    def request_permission(self, future):
        self._action("request permission")
        self._has_permission = abs(self._has_permission)
        future.set_result(self._has_permission > 0)

    def request_background_permission(self, future):
        self._action("request background permission")
        self._has_background_permission = abs(self._has_background_permission)
        future.set_result(self._has_background_permission > 0)

    def current_location(self, result):
        result.set_result(self._next_location())

    def start_tracking(self):
        self._action("start location updates")

    def stop_tracking(self):
        self._action("stop location updates")

    def simulate_update(self):
        self.interface.on_change(position=self._next_location())
