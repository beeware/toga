from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import toga

if TYPE_CHECKING:
    from typing import Self, TypeAlias

    PositionT: TypeAlias = toga.Position | tuple[int, int]
    """
    A representation of a 2D position, in CSS pixels. This can be:

    * A tuple of 2 integers `(x,y)`; or
    * An instance of [toga.Position][].
    """
    SizeT: TypeAlias = toga.Size | tuple[int, int]
    """
    A representation of a 2D size, in CSS pixels. This can be:

    * A tuple of 2 integers `(x,y)`; or
    * An instance of [toga.Size][].
    """


class LatLng(NamedTuple):
    """A geographic coordinate."""

    lat: float
    """Latitude"""

    lng: float
    """Longitude"""

    def __str__(self) -> str:
        return f"({self.lat:6f}, {self.lng:6f})"


class GeoPosition(LatLng):
    """A geographic position, as reported by the device's location service.

    A `GeoPosition` is a [`LatLng`][toga.LatLng] that also describes the altitude of
    the position, and the accuracy of the measurements. It can be used anywhere a
    `LatLng` is accepted. Only the latitude and longitude are considered when
    comparing `GeoPosition` instances, or comparing them with a `LatLng` or a tuple.
    """

    altitude: float | None = None
    """The altitude, in meters above mean sea level, or `None` if the altitude isn't
    known."""

    horizontal_accuracy: float | None = None
    """The radius of uncertainty of the latitude and longitude, in meters, or `None`
    if the accuracy isn't known."""

    vertical_accuracy: float | None = None
    """The uncertainty of the altitude, in meters, or `None` if the accuracy isn't
    known."""

    def __new__(
        cls,
        lat: float,
        lng: float,
        *,
        altitude: float | None = None,
        horizontal_accuracy: float | None = None,
        vertical_accuracy: float | None = None,
    ) -> Self:
        self = super().__new__(cls, lat, lng)
        self.altitude = altitude
        self.horizontal_accuracy = horizontal_accuracy
        self.vertical_accuracy = vertical_accuracy
        return self

    def _replace(self, **kwargs: float | None) -> Self:
        extra = {
            name: kwargs.pop(name, getattr(self, name))
            for name in ("altitude", "horizontal_accuracy", "vertical_accuracy")
        }
        base = super()._replace(**kwargs)
        return type(self)(base.lat, base.lng, **extra)

    __replace__ = _replace


class Position(NamedTuple):
    """A 2D position."""

    x: int
    """X coordinate, in CSS pixels."""

    y: int
    """Y coordinate, in CSS pixels."""

    def __str__(self) -> str:
        return f"({self.x}, {self.y})"

    def __add__(self, other):
        return Position(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Position(self.x - other.x, self.y - other.y)

    def __mul__(self, other):
        return Position(self.x * other, self.y * other)


class Size(NamedTuple):
    """A 2D size."""

    width: int
    """Width, in CSS pixels."""

    height: int
    """Height, in CSS pixels."""

    def __str__(self) -> str:
        return f"({self.width} x {self.height})"

    def __mul__(self, other):
        return Size(self.width * other, self.height * other)
