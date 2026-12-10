import pytest

import toga
from toga.constants import ScanTarget
from toga.style import Pack
from toga.widgets.camerapreview import target_frame

from ..conftest import skip_on_backends, skip_on_platforms
from .conftest import build_cleanup_test
from .properties import (  # noqa: F401
    test_enable_noop,
    test_focus_noop,
)

skip_on_platforms(
    "linux",
    "windows",
    reason="CameraPreview isn't implemented on this platform.",
    allow_module_level=True,
)
skip_on_backends(
    "toga_textual",
    reason="CameraPreview is not implemented on Textual.",
    allow_module_level=True,
)


@pytest.fixture
async def widget():
    return toga.CameraPreview(style=Pack(flex=1))


test_cleanup = build_cleanup_test(toga.CameraPreview)


async def test_target(widget, probe):
    """A target can be drawn over the camera picture, and removed."""
    assert probe.target_frame is None

    for target in [ScanTarget.SQUARE, ScanTarget.WIDE]:
        widget.target = target
        await probe.redraw(f"Target is {target}")
        assert probe.target_frame == pytest.approx(
            target_frame(target, probe.width, probe.height)
        )

    widget.target = None
    await probe.redraw("Target is removed")
    assert probe.target_frame is None
