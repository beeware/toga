from __future__ import annotations

from rubicon.objc import NSObject, objc_method, objc_property

from toga import GeoPosition

# for classes that need to be monkeypatched for testing
from toga_cocoa import libs as cocoa
from toga_cocoa.libs import CLAuthorizationStatus


def toga_location(location):
    """Convert a Cocoa location into a Toga GeoPosition."""
    # A negative accuracy indicates that the value is invalid; a vertical accuracy
    # that is non-positive indicates that the altitude is invalid.
    horizontal_accuracy = location.horizontalAccuracy
    vertical_accuracy = location.verticalAccuracy
    has_altitude = vertical_accuracy > 0.0

    return GeoPosition(
        location.coordinate.latitude,
        location.coordinate.longitude,
        altitude=location.altitude if has_altitude else None,
        horizontal_accuracy=horizontal_accuracy if horizontal_accuracy >= 0.0 else None,
        vertical_accuracy=vertical_accuracy if has_altitude else None,
    )


class TogaLocationDelegate(NSObject):
    interface = objc_property(object, weak=True)
    impl = objc_property(object, weak=True)

    @objc_method
    def locationManagerDidChangeAuthorization_(self, manager) -> None:
        while self.impl.permission_requests:
            future, permission = self.impl.permission_requests.pop()
            future.set_result(permission())

    @objc_method
    def locationManager_didUpdateLocations_(self, manager, locations) -> None:
        # The API *can* send multiple locations in a single update; they should be
        # sorted chronologically; only propagate the most recent one
        position = toga_location(locations[-1])

        # Set all outstanding location requests with location reported
        while self.impl.current_location_requests:
            future = self.impl.current_location_requests.pop()
            future.set_result(position)

        # If we're tracking, notify the change listener of the last location reported
        if self.impl._is_tracking:
            self.interface.on_change(position=position)

    @objc_method
    def locationManager_didFailWithError_(self, manager, error) -> None:
        # Cancel all outstanding location requests.
        while self.impl.current_location_requests:
            future = self.impl.current_location_requests.pop()
            future.set_exception(RuntimeError(f"Unable to obtain a location ({error})"))


class Location:
    def __init__(self, interface):
        self.interface = interface
        self.native = cocoa.CLLocationManager.alloc().init()
        self.delegate = TogaLocationDelegate.alloc().init()
        self.native.delegate = self.delegate
        self.delegate.interface = interface
        self.delegate.impl = self

        self._is_tracking = False
        self.permission_requests = []
        self.current_location_requests = []

    def has_permission(self):
        return self.native.authorizationStatus in {
            CLAuthorizationStatus.AuthorizedWhenInUse.value,
            CLAuthorizationStatus.AuthorizedAlways.value,
        }

    def has_background_permission(self):
        return (
            self.native.authorizationStatus
            == CLAuthorizationStatus.AuthorizedAlways.value
        )

    def request_permission(self, future):
        self.permission_requests.append((future, self.has_permission))
        self.native.requestWhenInUseAuthorization()

    def request_background_permission(self, future):
        self.permission_requests.append((future, self.has_background_permission))
        self.native.requestAlwaysAuthorization()

    def current_location(self, result):
        location = self.native.location
        if location is None:
            self.current_location_requests.append(result)
            self.native.requestLocation()
        else:
            result.set_result(toga_location(location))

    def start_tracking(self):
        # Ensure that background processing will occur
        self.native.allowsBackgroundLocationUpdates = True
        self.native.pausesLocationUpdatesAutomatically = False

        self._is_tracking = True
        self.native.startUpdatingLocation()

    def stop_tracking(self):
        self.native.stopUpdatingLocation()
        self._is_tracking = False
