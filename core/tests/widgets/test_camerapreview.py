import pytest

import toga
from toga.constants import ScanTarget
from toga.hardware.camera import CameraDevice
from toga_dummy.hardware.camera import Camera as DummyCamera
from toga_dummy.utils import (
    assert_action_not_performed,
    assert_action_performed,
    attribute_value,
)


@pytest.fixture
def widget():
    return toga.CameraPreview()


def test_widget_created(widget):
    """A CameraPreview can be created with minimal arguments."""
    assert widget._impl.interface == widget
    assert_action_performed(widget, "create CameraPreview")

    assert widget.device is None
    assert widget.target is None


def test_create_with_values():
    """A CameraPreview can be created with all available arguments."""
    device = CameraDevice(DummyCamera.CAMERA_2)
    widget = toga.CameraPreview(
        id="foobar",
        device=device,
        target=ScanTarget.SQUARE,
        # A style property
        width=256,
    )

    assert widget.id == "foobar"
    assert widget.device == device
    assert attribute_value(widget, "device") == device
    assert widget.target == ScanTarget.SQUARE
    assert attribute_value(widget, "target") == ScanTarget.SQUARE
    assert widget.style.width == 256


def test_disable_no_op(widget):
    """CameraPreview doesn't have a disabled state."""
    # Enabled by default
    assert widget.enabled

    # Try to disable the widget
    widget.enabled = False

    # Still enabled.
    assert widget.enabled


def test_focus_noop(widget):
    """Focus is a no-op."""
    widget.focus()
    assert_action_not_performed(widget, "focus")
