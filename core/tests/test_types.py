import copy
import pickle

import pytest

from toga.types import GeoPosition, LatLng, Position, Size


def test_geoposition_defaults():
    """A GeoPosition without optional values has no altitude or accuracy."""
    position = GeoPosition(-31.95, 115.86)

    assert position.lat == pytest.approx(-31.95)
    assert position.lng == pytest.approx(115.86)
    assert position.altitude is None
    assert position.horizontal_accuracy is None
    assert position.vertical_accuracy is None
    assert str(position) == "(-31.950000, 115.860000)"


def test_geoposition_optional_values():
    """A GeoPosition can describe altitude and accuracy."""
    position = GeoPosition(
        -31.95,
        115.86,
        altitude=20.1,
        horizontal_accuracy=10.2,
        vertical_accuracy=11.3,
    )

    assert position.altitude == pytest.approx(20.1)
    assert position.horizontal_accuracy == pytest.approx(10.2)
    assert position.vertical_accuracy == pytest.approx(11.3)


def test_geoposition_copy_and_replace():
    """Copying or replacing values preserves the altitude and accuracy."""
    position = GeoPosition(
        -31.95,
        115.86,
        altitude=20.1,
        horizontal_accuracy=10.2,
        vertical_accuracy=11.3,
    )

    for clone in [copy.copy(position), pickle.loads(pickle.dumps(position))]:
        assert clone == position
        assert clone.altitude == pytest.approx(20.1)
        assert clone.horizontal_accuracy == pytest.approx(10.2)
        assert clone.vertical_accuracy == pytest.approx(11.3)

    moved = position._replace(lat=1.5, altitude=30.0)
    assert isinstance(moved, GeoPosition)
    assert moved == LatLng(1.5, 115.86)
    assert moved.altitude == pytest.approx(30.0)
    assert moved.horizontal_accuracy == pytest.approx(10.2)
    assert moved.vertical_accuracy == pytest.approx(11.3)

    # __replace__ is used by copy.replace() on Python 3.13+
    replaced = position.__replace__(lng=5.5)
    assert replaced == LatLng(-31.95, 5.5)
    assert replaced.altitude == pytest.approx(20.1)

    # _make doesn't go through __new__; optional values default to None.
    made = GeoPosition._make([1, 2])
    assert made.altitude is None
    assert made.horizontal_accuracy is None
    assert made.vertical_accuracy is None


def test_geoposition_is_latlng():
    """A GeoPosition is a LatLng; only lat/lng are used for comparison."""
    position = GeoPosition(-31.95, 115.86, altitude=20.1, horizontal_accuracy=10.2)

    assert isinstance(position, LatLng)
    assert position == LatLng(-31.95, 115.86)
    assert position == (-31.95, 115.86)
    assert position != LatLng(-31.95, 115.87)
    assert hash(position) == hash((-31.95, 115.86))

    lat, lng = position
    assert (lat, lng) == (-31.95, 115.86)


def test_position_properties():
    """A Position NamedTuple has X and Y values."""
    p = Position(1, 2)
    assert p.x == 1
    assert p.y == 2
    assert str(p) == "(1, 2)"

    assert p == Position(1, 2)
    assert p != Position(1, 3)

    assert p == (1, 2)  # Tuple equivalence for backwards-compatibility
    assert p != (1, 3)


def test_add_positions():
    """The sum of two Positions combines their X and Y values"""
    assert Position(1, 2) + Position(3, 4) == Position(4, 6)


def test_sub_positions():
    """The difference of two Positions subtracts their X and Y values"""
    assert Position(1, 2) - Position(3, 4) == Position(-2, -2)


def test_mul_position():
    """Multiplying a Position multiplies its X and Y values"""
    assert Position(1, 2) * 2 == Position(2, 4)
    assert Position(1, 2) * 0.5 == Position(0.5, 1)
    assert Position(1, 2) * 0 == Position(0, 0)
    assert Position(1, 2) * -1 == Position(-1, -2)


def test_size_properties():
    """A Size NamedTuple has a width and height."""
    s = Size(1, 2)
    assert s.width == 1
    assert s.height == 2
    assert str(s) == "(1 x 2)"
    assert s == (1, 2)  # Tuple equivalence for backwards-compatibility


def test_mul_size():
    """Multiplying a Size multiplies its width and height values"""
    assert Size(1, 2) * 2 == Size(2, 4)
    assert Size(1, 2) * 0.5 == Size(0.5, 1)
    assert Size(1, 2) * 0 == Size(0, 0)
    assert Size(1, 2) * -1 == Size(-1, -2)
