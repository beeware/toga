import math
import os
from contextlib import contextmanager
from itertools import chain
from math import pi, radians, tan
from unittest.mock import call

import pytest
from PIL import Image, ImageChops

import toga
from toga import Font
from toga.colors import (
    BLACK,
    CORNFLOWERBLUE,
    GOLDENROD,
    REBECCAPURPLE,
    RED,
    TRANSPARENT,
    WHITE,
    rgb,
)
from toga.constants import Baseline, FillRule
from toga.fonts import BOLD, ITALIC
from toga.images import Image as TogaImage
from toga.style.pack import COLUMN, SYSTEM

from ...conftest import skip_on_backends
from ..conftest import build_cleanup_test
from ..properties import (  # noqa: F401
    test_alt_label,
    test_background_color,
    test_background_color_reset,
    test_background_color_transparent,
    test_enable_noop,
    test_flex_widget_size,
    test_focus_noop,
)

skip_on_backends(
    "toga_textual",
    reason="Canvas is not implemented on Textual.",
    allow_module_level=True,
)

test_cleanup = build_cleanup_test(toga.Canvas)


async def test_resize(widget, probe, on_resize_handler):
    """Resizing the widget causes on-resize events."""
    # Make the canvas visible against window background.
    widget.style.background_color = CORNFLOWERBLUE

    # Just manifesting the widget causes at least one resize event;
    # the most recent of which has a large
    await probe.redraw("Canvas should be full size of window")
    assert on_resize_handler.call_count >= 1
    assert on_resize_handler.call_args.args == (widget,)
    assert on_resize_handler.call_args.kwargs["width"] > 300
    assert on_resize_handler.call_args.kwargs["height"] > 300
    on_resize_handler.reset_mock()

    widget.style.width = 100
    await probe.redraw("Canvas should be tall and narrow")
    assert on_resize_handler.call_count >= 1
    assert on_resize_handler.call_args.args == (widget,)
    assert on_resize_handler.call_args.kwargs["width"] == 100
    assert on_resize_handler.call_args.kwargs["height"] > 300
    on_resize_handler.reset_mock()

    widget.style.height = 100
    await probe.redraw("Canvas should be small")
    assert on_resize_handler.call_count >= 1
    assert on_resize_handler.call_args.args == (widget,)
    assert on_resize_handler.call_args.kwargs["width"] == 100
    assert on_resize_handler.call_args.kwargs["height"] == 100
    on_resize_handler.reset_mock()

    del widget.style.width
    await probe.redraw("Canvas should be width of the screen")
    assert on_resize_handler.call_count >= 1
    assert on_resize_handler.call_args.args == (widget,)
    assert on_resize_handler.call_args.kwargs["width"] > 300
    assert on_resize_handler.call_args.kwargs["height"] == 100
    on_resize_handler.reset_mock()


async def test_resize_handler_modifies_layout(widget, probe):
    """A resize handler can modify the layout without recursing (#4842)."""
    label = toga.Label("Elsa")
    calls = []

    def on_resize(canvas, width, height, **kwargs):
        calls.append((width, height))
        label.text = "Kristoff"

    widget.on_resize = on_resize
    # Adding the label alters the size of the (flexible) canvas.
    widget.parent.insert(0, label)

    await probe.redraw(
        "Label should read 'Kristoff'",
        wait_for=lambda: label.text == "Kristoff",
    )
    assert label.text == "Kristoff"
    # Changing the label's text may alter the size of the canvas, so the handler
    # may be invoked more than once - but it must not recurse.
    assert 1 <= len(calls) <= 3


async def test_resize_not_fired_without_size_change(canvas, probe, on_resize_handler):
    """The resize handler isn't invoked when the canvas size doesn't change."""
    label = toga.Label("Elsa")
    canvas.parent.style.direction = COLUMN
    canvas.parent.insert(0, label)
    await probe.redraw("Canvas should be 200x200, below a label")
    assert on_resize_handler.call_args.kwargs["width"] == 200
    assert on_resize_handler.call_args.kwargs["height"] == 200
    on_resize_handler.reset_mock()

    # Changing the label's text alters the layout, but not the canvas size.
    label.text = "Kristoff"
    await probe.redraw("Label should read 'Kristoff'")

    # Adding a margin to the label moves the canvas without resizing it.
    label.style.margin_top = 20
    await probe.redraw("Canvas should have moved down")

    on_resize_handler.assert_not_called()


async def test_press(canvas, probe, on_press_handler, on_release_handler):
    "Press/release events trigger handlers"
    await probe.mouse_press(20, 30)
    await probe.redraw("Press has been handled")

    on_press_handler.assert_called_once_with(canvas, 20, 30)
    on_release_handler.assert_called_once_with(canvas, 20, 30)


async def test_activate(
    canvas,
    probe,
    on_press_handler,
    on_release_handler,
    on_activate_handler,
):
    """Activation events trigger handlers."""
    await probe.mouse_activate(20, 30)
    await probe.redraw("Activate has been handled")

    on_press_handler.assert_called_once_with(canvas, 20, 30)
    assert on_release_handler.mock_calls == [call(canvas, 20, 30), call(canvas, 20, 30)]
    on_activate_handler.assert_called_once_with(canvas, 20, 30)


async def test_drag(
    canvas,
    probe,
    on_press_handler,
    on_drag_handler,
    on_release_handler,
):
    """A drag event triggers a handler."""
    await probe.mouse_drag(20, 40, 70, 90)
    await probe.redraw("Drag has been handled")

    on_press_handler.assert_called_once_with(canvas, 20, 40)
    on_drag_handler.assert_called_once_with(canvas, 45, 65)
    on_release_handler.assert_called_once_with(canvas, 70, 90)


async def test_alt_press(canvas, probe, on_alt_press_handler, on_alt_release_handler):
    """An alternate press event triggers a handler."""
    await probe.alt_mouse_press(20, 40)
    await probe.redraw("Alt press has been handled")

    on_alt_press_handler.assert_called_once_with(canvas, 20, 40)
    on_alt_release_handler.assert_called_once_with(canvas, 20, 40)


async def test_alt_drag(
    canvas,
    probe,
    on_alt_press_handler,
    on_alt_drag_handler,
    on_alt_release_handler,
):
    """A drag event triggers a handler."""
    await probe.alt_mouse_drag(20, 40, 70, 90)
    await probe.redraw("Alternate drag has been handled")

    on_alt_press_handler.assert_called_once_with(canvas, 20, 40)
    on_alt_drag_handler.assert_called_once_with(canvas, 45, 65)
    on_alt_release_handler.assert_called_once_with(canvas, 70, 90)


async def test_image_data(canvas, probe):
    """The canvas can be saved as an image."""
    with canvas.stroke(stroke_style=RED):
        canvas.move_to(x=0, y=0)
        canvas.line_to(x=200, y=200)
        canvas.move_to(x=200, y=0)
        canvas.line_to(x=0, y=200)

        canvas.rect(2, 2, 198, 198)

    await probe.redraw("Test image has been drawn")

    image = canvas.as_image()
    imageview = toga.ImageView(image)
    canvas.window.content.add(imageview)

    await probe.redraw("Cloned image should be visible")

    # Cloned image is the right size. The platform may do DPI scaling;
    # let the probe determine the correct scaled size.
    probe.assert_image_size(
        image.size,
        (200, 200),
        screen=canvas.window.screen,
        window=canvas.window,
    )


def assert_reference(probe, reference, threshold=0.01, *, image=None):
    """Assert that the canvas currently matches a reference image, within an
    RMS threshold."""
    # Get the canvas image.
    image = image if image is not None else probe.get_image()
    scaled_image = image.resize((200, 200))

    # Look for a platform-specific reference variant.
    reference_variant = probe.reference_variant(reference)
    path = toga.App.app.paths.app / f"resources/canvas/{reference_variant}.png"
    save_dir = toga.App.app.paths.data / "canvas"

    def save():
        print(f"Saving to {save_dir}")
        save_dir.mkdir(parents=True, exist_ok=True)
        scaled_image.save(save_dir / f"{reference_variant}.png")
        image.save(save_dir / f"{reference_variant}-full.png")

    # If a reference image exists, scale the image to the same size as the
    # reference, and do an MSE comparison on every pixel in 0-1 RGBa
    # (premultiplied) colorspace.
    if path.exists():
        reference_image = Image.open(path)

        difference = ImageChops.difference(
            scaled_image.convert("RGBa"),
            reference_image.convert("RGBa"),
        )
        # We're using Python 3.12 for testbed, which means we're using
        # unofficial Pillow 11.0 binaries that don't have the non-deprecated
        # API.
        if toga.platform.current_platform in {"android", "iOS"}:
            diff_data = difference.getdata()
        else:
            diff_data = difference.get_flattened_data()

        total_error = sum((diff / 255) ** 2 for diff in chain.from_iterable(diff_data))
        rmse = math.sqrt(total_error / 160_000)  # 200w * 200h * 4 bands
        # If the delta exceeds threshold, save the test image and fail the test.
        if rmse > threshold:
            save()
            pytest.fail(f"Rendered image doesn't match reference (RMSE=={rmse})")
    else:
        save()
        pytest.fail(f"Couldn't find {reference_variant!r} reference image")


async def test_transparency(canvas, probe):
    """Transparency is preserved in captured images."""
    canvas.style.background_color = TRANSPARENT

    # Draw a rectangle. move_to is implied
    canvas.begin_path()
    canvas.rect(x=20, y=20, width=120, height=120)
    canvas.fill(fill_style=REBECCAPURPLE)

    canvas.begin_path()
    canvas.rect(x=60, y=60, width=120, height=120)
    canvas.fill(fill_style=rgb(0x33, 0x66, 0x99, 0.5))

    await probe.redraw("Image with transparent content and background")
    assert_reference(probe, "transparency")


async def test_paths(canvas, probe):
    """A path can be drawn."""

    # A filled path closes automatically.
    canvas.begin_path()
    canvas.move_to(20, 20)
    canvas.line_to(140, 20)
    canvas.line_to(20, 140)
    canvas.fill()

    # A stroked path requires an explicit close. For an open stroke, see test_stroke.
    canvas.begin_path()
    # When there are two consecutive move_tos, the first one should leave no trace.
    canvas.move_to(140, 140)
    canvas.move_to(180, 180)
    canvas.line_to(180, 60)
    canvas.line_to(60, 180)
    canvas.close_path()
    canvas.stroke()

    # An empty path should not appear.
    canvas.begin_path()
    canvas.close_path()
    canvas.stroke(stroke_style=RED)

    # An empty path should not appear when filled, either.
    canvas.begin_path()
    canvas.fill(fill_style=RED)

    # A path containing only move_to commands should not appear.
    canvas.begin_path()
    canvas.move_to(140, 140)
    canvas.move_to(160, 160)
    canvas.stroke(stroke_style=RED)

    # A path is not cleared after being stroked or filled.
    canvas.move_to(20, 10)
    canvas.line_to(60, 10)
    canvas.stroke(stroke_style=CORNFLOWERBLUE, line_width=10)
    canvas.move_to(60, 10)
    canvas.line_to(100, 10)
    canvas.fill(fill_style=REBECCAPURPLE)
    canvas.line_to(140, 10)
    canvas.stroke()

    await probe.redraw("Pair of triangles and a black line should be drawn")
    assert_reference(probe, "paths", threshold=0.02)


async def test_bezier_curve(canvas, probe):
    """A Bézier curve can be drawn."""

    canvas.begin_path()
    canvas.move_to(100, 44)
    canvas.bezier_curve_to(100, 40, 92, 20, 60, 20)
    canvas.bezier_curve_to(12, 20, 12, 80, 12, 80)
    canvas.bezier_curve_to(12, 108, 44, 144, 100, 172)
    canvas.bezier_curve_to(156, 144, 188, 108, 188, 80)
    canvas.bezier_curve_to(188, 80, 188, 20, 140, 20)
    canvas.bezier_curve_to(116, 20, 100, 40, 100, 44)
    canvas.stroke()

    await probe.redraw("Heart should be drawn")
    assert_reference(probe, "bezier_curve", threshold=0.03)


async def test_quadratic_curve(canvas, probe):
    """A quadratic curve can be drawn."""

    canvas.begin_path()
    canvas.move_to(100, 20)
    canvas.quadratic_curve_to(20, 20, 20, 80)
    canvas.quadratic_curve_to(20, 140, 60, 140)
    canvas.quadratic_curve_to(60, 172, 28, 180)
    canvas.quadratic_curve_to(76, 172, 110, 140)
    canvas.quadratic_curve_to(180, 140, 180, 80)
    canvas.quadratic_curve_to(180, 20, 100, 20)
    canvas.stroke()

    await probe.redraw("Quote bubble should be drawn")
    assert_reference(probe, "quadratic_curve", threshold=0.03)


async def test_arc(canvas, probe):
    # The default width of 1.0 causes enough antialiasing that it's harder to compare.
    canvas.line_width = 2.0

    """An arc can be drawn."""
    canvas.begin_path()

    # Face
    canvas.arc(100, 100, 80)

    # Smile (exactly half a turn)
    canvas.move_to(150, 100)
    canvas.arc(100, 100, 50, 0, pi, counterclockwise=False)

    # Hair (exactly half a turn, but in the opposite direction)
    canvas.move_to(190, 100)
    canvas.arc(100, 100, 90, 0, pi, counterclockwise=True)

    # Left eye
    canvas.move_to(70, 70)
    canvas.arc(64, 70, 6)

    # Right eye
    canvas.move_to(130, 70)
    canvas.arc(124, 70, 6)

    canvas.stroke()

    # Left eyebrow (less than half a turn)
    canvas.begin_path()
    canvas.arc(64, 70, 12, pi * 3 / 4, pi * 6 / 4)
    canvas.stroke()

    # Right eyebrow (less than half a turn, crossing the zero angle)
    canvas.begin_path()
    canvas.arc(124, 70, 12, pi * 6 / 4, pi * 1 / 4)
    canvas.stroke()

    await probe.redraw("Smiley face should be drawn")
    assert_reference(probe, "arc", threshold=0.03)


async def test_ellipse(canvas, probe):
    """An ellipse can be drawn."""

    # Nucleus (filled circle)
    canvas.move_to(90, 100)
    canvas.ellipse(100, 100, 20, 20)
    canvas.fill(fill_style=RED)

    # Purple orbit
    canvas.begin_path()
    canvas.ellipse(100, 100, 90, 20, rotation=pi * 3 / 4)
    canvas.stroke(stroke_style=REBECCAPURPLE)

    # Blue orbit (more than half a turn)
    canvas.begin_path()
    canvas.ellipse(
        100,
        100,
        radiusx=20,
        radiusy=90,
        rotation=-pi / 4,
        startangle=pi * 7 / 4,
        endangle=pi / 4,
        counterclockwise=True,
    )
    canvas.stroke(stroke_style=CORNFLOWERBLUE)

    # Yellow orbit (more than half a turn)
    canvas.begin_path()
    canvas.ellipse(
        100,
        100,
        radiusx=20,
        radiusy=90,
        startangle=pi / 4,
        endangle=pi * 7 / 4,
    )
    canvas.stroke(stroke_style=GOLDENROD)

    await probe.redraw("Atom should be drawn")
    assert_reference(probe, "ellipse", threshold=0.02)


async def test_ellipse_path(canvas, probe):
    """An elliptical arc can be connected to other segments of a path."""

    ellipse_args = {
        "x": 100,
        "y": 100,
        "radiusx": 70,
        "radiusy": 40,
        "rotation": radians(30),
    }

    # Start of path -> arc
    canvas.ellipse(**ellipse_args, startangle=radians(80), endangle=radians(160))
    # Arc -> arc
    canvas.ellipse(**ellipse_args, startangle=radians(220), endangle=radians(260))
    canvas.stroke()

    canvas.begin_path()
    canvas.move_to(120, 20)
    # Move -> arc
    canvas.ellipse(**ellipse_args, startangle=radians(280), endangle=radians(340))
    # Arc -> line
    canvas.line_to(180, 50)
    canvas.stroke(stroke_style=RED)

    canvas.begin_path()
    canvas.move_to(180, 180)
    canvas.line_to(180, 160)
    # Line -> arc
    canvas.ellipse(**ellipse_args, startangle=radians(10), endangle=radians(60))
    canvas.stroke(stroke_style=CORNFLOWERBLUE)

    await probe.redraw("Broken ellipse with connected lines should be drawn")
    assert_reference(probe, "ellipse_path", threshold=0.02)


async def test_rect(canvas, probe):
    """A rectangle can be drawn."""

    # Draw a rectangle. move_to is implied
    canvas.begin_path()
    canvas.rect(x=20, y=60, width=160, height=100)
    canvas.fill(fill_style=REBECCAPURPLE)

    await probe.redraw("Filled rectangle should be drawn")
    assert_reference(probe, "rect")


async def test_round_rect(canvas, probe):
    "A rounded rectangle can be drawn"

    class Corner:
        def __init__(self, x, y):
            self.x = x
            self.y = y

    # Draw a rounded rectangle. move_to is implied
    canvas.begin_path()
    canvas.round_rect(x=20, y=10, width=160, height=80, radii=[5, 30, Corner(50, 30)])
    canvas.fill(fill_style=GOLDENROD)
    canvas.stroke(stroke_style=REBECCAPURPLE)

    # Draw a rounded rectangle with negative width, height
    canvas.begin_path()
    canvas.round_rect(
        x=190, y=180, width=-160, height=-80, radii=[0, 30, Corner(50, 60)]
    )
    canvas.fill(fill_style=CORNFLOWERBLUE)
    canvas.stroke(stroke_style=BLACK)

    await probe.redraw("Filled and stroked rounded rectangles should be drawn")
    assert_reference(probe, "round_rect", threshold=0.016)


async def test_fill(canvas, probe):
    """A fill can be drawn with primitives."""
    # Draw a closed path
    canvas.begin_path()
    canvas.move_to(x=60, y=10)
    canvas.line_to(x=30, y=110)
    canvas.line_to(x=110, y=50)
    canvas.line_to(x=10, y=50)
    canvas.line_to(x=90, y=110)
    canvas.fill(fill_style=REBECCAPURPLE)

    # Same path (slightly offset), but with EVENODD winding.
    canvas.begin_path()
    canvas.move_to(x=140, y=90)
    canvas.line_to(x=110, y=190)
    canvas.line_to(x=190, y=130)
    canvas.line_to(x=90, y=130)
    canvas.line_to(x=170, y=190)
    canvas.fill(fill_style=CORNFLOWERBLUE, fill_rule=FillRule.EVENODD)

    await probe.redraw("Stars should be drawn")
    assert_reference(probe, "fill")


async def test_stroke(canvas, probe):
    """A stroke can be drawn with primitives."""
    # Draw a closed path
    canvas.begin_path()
    canvas.move_to(x=20, y=20)
    canvas.line_to(x=100, y=20)
    canvas.line_to(x=180, y=180)
    canvas.line_to(x=100, y=180)
    canvas.close_path()
    canvas.stroke(stroke_style=REBECCAPURPLE)

    # Draw an open path inside it
    canvas.begin_path()
    # At the start of a path, line_to is equivalent to move_to.
    canvas.line_to(x=50, y=40)
    canvas.line_to(x=90, y=40)
    canvas.line_to(x=150, y=160)
    canvas.line_to(x=110, y=160)
    canvas.stroke(stroke_style=CORNFLOWERBLUE)

    await probe.redraw("Stroke should be drawn")
    assert_reference(probe, "stroke")


async def test_odd_and_zero_dash_pattern(canvas, probe):
    """Odd-length dash patterns should be doubled, and empty should reset to solid."""
    with canvas.stroke(line_dash=[5], line_width=10):
        # Should be 5-5 (-----     -----     )
        canvas.move_to(10, 50)
        canvas.line_to(190, 50)

    with canvas.stroke(line_dash=[10, 5, 3], line_width=10):
        # Should be 10-5-3-10-5-3
        # (----------     ---          -----   ----------     ---          -----   )
        canvas.move_to(10, 100)
        canvas.line_to(190, 100)

    with canvas.stroke(line_dash=[], line_width=10):
        # Should be a solid line
        canvas.move_to(10, 150)
        canvas.line_to(190, 150)

    await probe.redraw("Stroke should be drawn")
    assert_reference(probe, "odd_dash_pattern", threshold=0.025)


async def test_stroke_and_fill(canvas, probe):
    "A shape drawn with primitives can be stroked and filled."
    # Draw a closed path
    canvas.begin_path()
    canvas.move_to(x=20, y=20)
    canvas.line_to(x=100, y=20)
    canvas.line_to(x=180, y=180)
    canvas.line_to(x=100, y=180)
    canvas.close_path()
    canvas.stroke(stroke_style=REBECCAPURPLE, line_width=2.0)
    canvas.fill(fill_style=CORNFLOWERBLUE)

    # Draw an open path inside it
    canvas.begin_path()
    # At the start of a path, line_to is equivalent to move_to.
    canvas.line_to(x=50, y=40)
    canvas.line_to(x=90, y=40)
    canvas.line_to(x=150, y=160)
    canvas.line_to(x=110, y=160)
    canvas.fill(fill_style=GOLDENROD, fill_rule=FillRule.EVENODD)
    canvas.stroke(stroke_style=REBECCAPURPLE, line_width=2.0)

    await probe.redraw("Stroke should be drawn")
    assert_reference(probe, "stroke_and_fill")


async def test_closed_path_state(canvas, probe):
    """A closed path can be built with a state."""

    # Build a parallelogram path
    with canvas.close_path():
        canvas.move_to(x=20, y=20)
        canvas.line_to(x=100, y=20)
        canvas.line_to(x=180, y=180)
        canvas.line_to(x=100, y=180)

    # Draw it with a thick dashed line
    canvas.stroke(stroke_style=REBECCAPURPLE, line_width=5, line_dash=[20, 30])

    await probe.redraw("Closed path should be drawn with state")
    assert_reference(probe, "closed_path_state")


async def test_fill_state(canvas, probe):
    """A fill path can be built with a state."""

    # Build a filled parallelogram
    with canvas.fill(fill_style=REBECCAPURPLE):
        canvas.move_to(x=20, y=20)
        canvas.line_to(x=100, y=20)
        canvas.line_to(x=180, y=180)
        canvas.line_to(x=100, y=180)

    await probe.redraw("Fill should be drawn with state")
    assert_reference(probe, "fill_state")


async def test_stroke_state(canvas, probe):
    """A stroke can be drawn with a state."""
    # Draw a thin line
    with canvas.stroke(stroke_style=REBECCAPURPLE):
        canvas.move_to(x=40, y=20)
        canvas.line_to(x=80, y=180)

    # Draw a thick dashed line
    with canvas.stroke(stroke_style=CORNFLOWERBLUE, line_width=20, line_dash=[20, 10]):
        canvas.move_to(x=80, y=20)
        canvas.line_to(x=120, y=180)

    await probe.redraw("Stroke should be drawn with state")
    assert_reference(probe, "stroke_state")


async def test_stroke_and_fill_state(canvas, probe):
    """A shape can be stroked and filled using states."""

    # Draw a filled parallelogram
    with canvas.fill(fill_style=REBECCAPURPLE):
        canvas.move_to(x=20, y=20)
        with canvas.stroke(
            stroke_style=CORNFLOWERBLUE, line_width=20, line_dash=[20, 10]
        ):
            # canvas.move_to(x=20, y=20)
            canvas.line_to(x=100, y=20)
            canvas.line_to(x=180, y=180)
            canvas.line_to(x=100, y=180)

    await probe.redraw("Stroke and Fill should be drawn with state")
    assert_reference(probe, "stroke_and_fill_state")


async def test_nested_stroke_and_fill_state(canvas, probe):
    """Inner states don't override unsupplied attributes."""
    with canvas.fill(fill_style=GOLDENROD), canvas.fill():
        # Should still be goldenrod
        canvas.rect(10, 10, 50, 50)

    with (
        canvas.stroke(stroke_style=REBECCAPURPLE, line_width=15, line_dash=[15, 14]),
        canvas.stroke(),
    ):
        # Should still be wide, dashed, and purple
        canvas.move_to(100, 10)
        canvas.line_to(100, 150)

    await probe.redraw("Nested stroke and fill states should be drawn")
    assert_reference(probe, "nested_stroke_and_fill_state")


# Utility methods to abstract how context is saved and restored. Context attributes
# (including transform) should behave the same whether one uses the state() context
# manager or the save() and restore() methods.


@contextmanager
def reset_transform(canvas):
    try:
        yield
    finally:
        canvas.reset_transform()


def state_context_manager(canvas):
    # Is already a context manager:
    return canvas.state()


@contextmanager
def save_and_restore(canvas):
    canvas.save()
    try:
        yield
    finally:
        canvas.restore()


@pytest.mark.parametrize(
    "restore_method",
    [
        reset_transform,
        state_context_manager,
        save_and_restore,
    ],
)
async def test_transforms(canvas, probe, restore_method):
    """Transforms can be applied."""

    # Draw a rectangle after a horizontal translation
    with restore_method(canvas):
        canvas.translate(160, 20)
        canvas.rect(0, 0, 20, 60)
        canvas.fill(fill_style=CORNFLOWERBLUE)

    with restore_method(canvas):
        canvas.begin_path()
        canvas.rotate(pi / 4)
        canvas.rect(200, 0, 20, 60)
        canvas.fill(fill_style=REBECCAPURPLE)

    with restore_method(canvas):
        canvas.begin_path()
        canvas.scale(2, 5)
        canvas.rect(10, 10, 10, 10)
        canvas.fill(fill_style=GOLDENROD)

    canvas.begin_path()
    canvas.translate(100, 60)
    canvas.rotate(pi / 7 * 4)
    canvas.scale(5, 2)
    canvas.rect(2, 2, 10, 10)
    canvas.fill()

    await probe.redraw("Transforms can be applied")
    assert_reference(probe, "transforms")


async def test_transforms_as_context_managers(canvas, probe):
    """Transforms can be used as context managers."""
    # Draw the same image as test_transforms above, but using the transforms as context
    # managers.
    with canvas.translate(160, 20):
        canvas.rect(0, 0, 20, 60)
        canvas.fill(fill_style=CORNFLOWERBLUE)

    with canvas.rotate(pi / 4):
        canvas.begin_path()
        canvas.rect(200, 0, 20, 60)
        canvas.fill(fill_style=REBECCAPURPLE)

    with canvas.scale(2, 5):
        canvas.begin_path()
        canvas.rect(10, 10, 10, 10)
        canvas.fill(fill_style=GOLDENROD)

    with canvas.translate(100, 60):
        canvas.begin_path()
        canvas.rotate(pi / 7 * 4)
        canvas.scale(5, 2)
        canvas.rect(2, 2, 10, 10)
        canvas.fill()

    await probe.redraw("Transforms can be applied")
    assert_reference(probe, "transforms")


async def test_transforms_mid_path(canvas, probe):
    """Transforms can be applied mid-path."""

    # See #4474. Right now, Windows doesn't properly stretch the stroke to account for
    # transforms, *if* the stroke width is 1. Once that's fixed, we should test both 1
    # and 2 (or a larger number).
    canvas.line_width = 2.0

    # draw a series of rotated rectangles
    canvas.begin_path()
    canvas.translate(100, 100)
    with canvas.state():
        for _ in range(12):
            canvas.rect(50, 0, 10, 10)
            canvas.scale(1.1, 1)
            canvas.rotate(math.pi / 6)

    canvas.fill()
    canvas.stroke(stroke_style=GOLDENROD)

    # draw a series of line segments
    canvas.begin_path()
    canvas.move_to(25, 0)
    for _ in range(12):
        canvas.line_to(25, 0)
        canvas.rotate(math.pi / 6)
        canvas.translate(5, 3)
    canvas.close_path()
    canvas.reset_transform()

    # See #4044. reset_transform() on macOS and iOS also resets other context
    # attributes, including line width.
    canvas.line_width = 2.0

    canvas.move_to(110, 100)
    canvas.scale(5, 1)
    canvas.ellipse(20, 100, 2, 20, 0, 0, 2 * pi)
    canvas.stroke(stroke_style=CORNFLOWERBLUE)

    await probe.redraw("Transforms can be applied")
    assert_reference(probe, "transforms_mid_path", threshold=0.015)


async def test_singular_transforms(canvas, probe):
    """Singular transforms behave reasonably."""
    canvas.begin_path()
    with canvas.state():
        # flip about the line x = y
        canvas.rotate(-pi / 2)
        canvas.scale(-1, 1)

        canvas.move_to(40, 20)
        canvas.line_to(80, 20)
        canvas.line_to(100, 30)

        with canvas.state():
            # Apply a scale factor of zero
            canvas.scale(0.9, 0)
            canvas.line_to(180, 20)

        canvas.rotate(pi / 4)
        canvas.line_to(180, 20)

        canvas.stroke(stroke_style=GOLDENROD, line_width=8)

    # Same shape, but not flipped, using reset_transform()
    canvas.begin_path()

    canvas.move_to(40, 20)
    canvas.line_to(80, 20)
    canvas.line_to(100, 30)

    # Apply a scale factor of zero
    canvas.scale(0.9, 0)
    canvas.line_to(180, 20)
    # Total transform is singular
    canvas.reset_transform()

    canvas.rotate(pi / 4)
    canvas.line_to(180, 20)

    canvas.stroke(stroke_style=CORNFLOWERBLUE, line_width=8)

    canvas.reset_transform()
    canvas.begin_path()
    canvas.scale(0, 0.9)
    canvas.translate(50, 50)

    canvas.rect(0, 0, 25, 25)

    # Should draw nothing.
    canvas.fill()
    canvas.stroke(line_width=10)

    await probe.redraw("Transforms can be applied")
    assert_reference(probe, "singular_transforms")


async def test_reset_transform(canvas, probe):
    """Transform can be reset (and doesn't affect other attributes)."""

    i = 1

    def draw_square(canvas, offset=False):
        nonlocal i

        offset = 15 if offset else 0
        with canvas.fill(), canvas.stroke():
            canvas.rect(10 + offset, 10 + offset, 40, 40)

        with canvas.state(fill_style=WHITE):
            # The text is *partly* for helpful visual labeling, but it also makes sure
            # text isn't getting transformed differently in the screenshot.
            canvas.fill_text(i, 15 + offset, 10 + offset, baseline=Baseline.TOP)

        i += 1

    # Confirm this is a no-op.
    canvas.reset_transform()

    # 1. Top left, default black-on-black
    canvas.line_width = 2
    draw_square(canvas)

    # 2. Top right, purple-on-blue
    canvas.translate(110, 0)
    canvas.fill_style = CORNFLOWERBLUE
    canvas.stroke_style = REBECCAPURPLE
    canvas.line_width = 10
    canvas.line_dash = [8, 3, 4, 3]
    draw_square(canvas)

    with canvas.state():
        # 3. Bottom right, red-on-yellow
        canvas.translate(0, 110)
        canvas.fill_style = GOLDENROD
        canvas.stroke_style = RED
        canvas.line_width = 4
        canvas.line_dash = [2, 2]
        draw_square(canvas)

        # 4. Top left (true origin), still red-on-yellow
        canvas.reset_transform()
        draw_square(canvas, offset=True)

    # 5. Top right, purple-on-blue (back out of substate)
    draw_square(canvas, offset=True)

    await probe.redraw("Transform can be reset")
    assert_reference(probe, "reset_transform", threshold=0.015)

    if getattr(probe, "screenshot_reset_transform", False):
        # On iOS, Cocoa, and Android, differing coordinate systems or parent transforms
        # mean that resetting transform can potentially make the on-screen widget look
        # different from the image saved directly from it. So test a screenshot as well,
        # just to make sure.
        screenshot = canvas.window.as_image(format=Image.Image)
        # Resize to correct for screen resolution, then crop to the canvas.
        crop_size = canvas.as_image().width
        screenshot = screenshot.crop((0, 0, crop_size, crop_size)).resize((200, 200))
        print("Transforms also work when saved as an image.")
        assert_reference(probe, "reset_transform", image=screenshot)


async def test_window_screenshot_with_margin(canvas, probe, main_window_probe):
    """A Canvas with a non-zero offset is not clipped in a window screenshot (#2208)."""
    if not getattr(main_window_probe, "supports_as_image", False):
        pytest.skip("Window.as_image() is not supported on this backend")

    margin = 20
    canvas.style.margin = margin
    canvas.translate(50, 50)
    canvas.reset_transform()
    with canvas.fill(fill_style=REBECCAPURPLE):
        canvas.rect(0, 0, 40, 40)

    await probe.redraw(
        "Canvas with margin should render at offset in window screenshot"
    )

    window_image = canvas.window.as_image(format=Image.Image)
    canvas_image = canvas.as_image(format=Image.Image)

    scale = canvas_image.width / canvas.layout.content_width
    left = round(margin * scale)
    top = round(margin * scale)
    size = round(40 * scale)

    cropped = window_image.crop((left, top, left + size, top + size))
    expected = canvas_image.crop((0, 0, size, size))

    for x, y in [(5, 5), (size - 5, 5), (5, size - 5), (size - 5, size - 5)]:
        assert cropped.getpixel((x, y))[:3] == expected.getpixel((x, y))[:3]


@pytest.mark.xfail(
    condition=os.environ.get("RUNNING_IN_CI") != "true",
    reason="Canvas tests are unstable outside of CI. Manual inspection may be required",
)
async def test_fill_and_stroke_text(canvas, probe):
    """Text can be measured and filled/stroked."""

    # Use fonts which look different from the system fonts on all platforms.
    Font.register("Droid Serif", "resources/fonts/DroidSerif-Regular.ttf")
    Font.register("Droid Serif", "resources/fonts/DroidSerif-Bold.ttf", weight=BOLD)
    Font.register("Endor", "resources/fonts/ENDOR___.ttf")

    hello_text = "Hello"
    hello_font = Font("Droid Serif", 12)
    hello_size = canvas.measure_text(hello_text, hello_font)

    with canvas.stroke(stroke_style=CORNFLOWERBLUE):
        canvas.rect(
            100 - (hello_size[0] // 2),
            10,
            hello_size[0],
            hello_size[1],
        )
    with canvas.state():
        canvas.fill_style = REBECCAPURPLE
        canvas.fill_text(
            hello_text,
            100 - (hello_size[0] // 2),
            10,
            font=hello_font,
            baseline=Baseline.TOP,
        )

    world_text = "World!"
    world_font = Font("Endor", 22)
    world_size = canvas.measure_text(world_text, font=world_font)

    with canvas.stroke(stroke_style=CORNFLOWERBLUE):
        canvas.rect(
            100 - (world_size[0] // 2),
            100 - world_size[1],
            world_size[0],
            world_size[1],
        )
    with canvas.state():
        canvas.line_width = 1
        canvas.stroke_text(
            world_text,
            100 - (world_size[0] // 2),
            100,
            font=world_font,
            baseline=Baseline.BOTTOM,
        )

    toga_text = "Toga"
    toga_font = Font("Droid Serif", 45, weight=BOLD)
    toga_size = canvas.measure_text(toga_text, font=toga_font)

    with canvas.stroke(stroke_style=CORNFLOWERBLUE):
        canvas.rect(
            100 - (toga_size[0] // 2),
            150 - (toga_size[1] // 2),
            toga_size[0],
            toga_size[1],
        )

    canvas.stroke_style = REBECCAPURPLE
    canvas.fill_style = CORNFLOWERBLUE
    kwargs = {
        "text": toga_text,
        "x": 100 - (toga_size[0] // 2),
        "y": 150,
        "font": toga_font,
        "baseline": Baseline.MIDDLE,
    }
    canvas.fill_text(**kwargs)
    canvas.stroke_text(**kwargs)

    await probe.redraw("Text should be drawn")
    # 0.035 is equivalent to 49 pixels out of 4,000 being 100% the wrong color
    # (in premultiplied RGBa space). However, fonts are the worst case for evaluating
    # with RMSE, as they are 100% edges; and due to minor font rendering discrepancies
    # and antialiasing introduced by image scaling, edges are the source of error. Of
    # note, though: Gtk on Wayland is the only backend that needs it set this high.
    # Everything else falls below 0.02.
    assert_reference(probe, "write_text", threshold=0.035)


@pytest.mark.xfail(
    condition=os.environ.get("RUNNING_IN_CI") != "true",
    reason="may fail outside of a GitHub runner environment",
)
async def test_multiline_text(canvas, probe):
    """Multiline text can be measured and written."""

    # Vertical guidelines
    X = [10, 75, 140]
    with canvas.stroke(stroke_style=RED):
        for x in X:
            canvas.move_to(x, 0)
            canvas.line_to(x, canvas.style.height)

    def caption(baseline):
        return f"{baseline.name.capitalize()}\nTwo\nThree"

    # ALPHABETIC baseline
    y = 30
    with canvas.stroke(stroke_style=RED):
        canvas.move_to(0, y)
        canvas.line_to(canvas.style.width, y)

    # Default baseline (ALPHABETIC), with default font and various sizes.
    x = X[0]
    for size in [8, 12, 16, 20]:
        text = f"{size:02d}"
        font = Font(SYSTEM, size)
        canvas.fill_text(text, x, y, font=font)
        x += canvas.measure_text(text, font)[0] + 5

    # Empty text: this should have no effect on the image, but make sure it's
    # accepted.
    canvas.fill_text("", X[1], y)

    # Explicit ALPHABETIC baseline, with default font and size but specified
    # line height. On most systems, this will go off the right edge of the canvas.
    line_height = 2.5
    canvas.fill_text(caption(Baseline.ALPHABETIC), X[2], y, line_height=line_height)

    # Other baselines, with default font but specified size
    y = 130
    with canvas.stroke(stroke_style=RED):
        canvas.move_to(0, y)
        canvas.line_to(canvas.style.width, y)
    font = Font(SYSTEM, 12)

    for i, baseline in enumerate([Baseline.BOTTOM, Baseline.MIDDLE, Baseline.TOP]):
        text = caption(baseline)
        width, height = canvas.measure_text(text, font)
        left = X[i]
        match baseline:
            case Baseline.TOP:
                top = y
            case Baseline.MIDDLE:
                top = round(y - (height / 2))
            case Baseline.BOTTOM:
                top = y - height

        with canvas.stroke(stroke_style=CORNFLOWERBLUE):
            canvas.rect(left, top, width, height)

        canvas.fill_text(text, left, y, font=font, baseline=baseline)

    await probe.redraw("Multiple text blocks should be drawn")
    assert_reference(probe, "multiline_text")


@pytest.mark.xfail(
    condition=os.environ.get("RUNNING_IN_CI") != "true",
    reason="may fail outside of a GitHub runner environment",
)
async def test_write_text_and_path(canvas, probe):
    "Text doesn't affect the current path."

    # Use fonts which look different from the system fonts on all platforms.
    Font.register("Droid Serif", "resources/fonts/DroidSerif-Regular.ttf")

    hello_text = "Hello"
    hello_font = Font("Droid Serif", 24)
    hello_size = canvas.measure_text(hello_text, hello_font)

    # start building a path
    canvas.begin_path()
    canvas.rect(
        100 - (hello_size[0] // 2),
        10,
        hello_size[0],
        hello_size[1],
    )

    # Draw some text independent of the path
    # Uses fill color of black.
    canvas.fill_text(
        hello_text,
        100 - (hello_size[0] // 2),
        10,
        font=hello_font,
        baseline=Baseline.TOP,
    )

    # continue building the path
    canvas.move_to(
        100 - (hello_size[0] // 2),
        10,
    )
    canvas.line_to(
        100 + (hello_size[0] // 2),
        10 + hello_size[1],
    )

    # now stroke the path, but *not* the text
    canvas.stroke(stroke_style=CORNFLOWERBLUE)

    await probe.redraw("Text and path should be drawn independently")
    assert_reference(probe, "write_text_and_path", 0.04)


def _draw_font_variants(canvas, family):
    variants = [
        (f"{family}", {}),
        (f"{family} bold", {"weight": BOLD}),
        (f"{family} italic", {"style": ITALIC}),
        (f"{family} bold italic", {"weight": BOLD, "style": ITALIC}),
    ]
    canvas.fill_style = REBECCAPURPLE
    y = 10
    for text, kwargs in variants:
        font = Font(family, 14, **kwargs)
        canvas.fill_text(text, 10, y, font=font, baseline=Baseline.TOP)
        y += 45


@pytest.mark.xfail(
    condition=os.environ.get("RUNNING_IN_CI") != "true",
    reason="Canvas tests are unstable outside of CI. Manual inspection may be required",
)
async def test_endor_font_variants(canvas, probe):
    """Endor font can be rendered in normal, bold, italic, and bold-italic."""
    Font.register("Endor", "resources/fonts/ENDOR___.ttf")
    Font.register("Endor", "resources/fonts/ENDOR___.ttf", weight=BOLD)
    Font.register("Endor", "resources/fonts/ENDOR___.ttf", style=ITALIC)
    Font.register("Endor", "resources/fonts/ENDOR___.ttf", weight=BOLD, style=ITALIC)

    _draw_font_variants(canvas, "Endor")

    await probe.redraw("Endor font variants should be rendered")
    assert_reference(probe, "endor_font_variants", threshold=0.04)


@pytest.mark.xfail(
    condition=os.environ.get("RUNNING_IN_CI") != "true",
    reason="Canvas tests are unstable outside of CI. Manual inspection may be required",
)
async def test_roboto_font_variants(canvas, probe):
    """Roboto font can be rendered in normal, bold, italic, and bold-italic."""
    Font.register("Roboto", "resources/fonts/Roboto-Regular.ttf")
    Font.register("Roboto", "resources/fonts/Roboto-Bold.ttf", weight=BOLD)
    Font.register("Roboto", "resources/fonts/Roboto-Italic.ttf", style=ITALIC)
    Font.register(
        "Roboto",
        "resources/fonts/Roboto-BoldItalic.ttf",
        weight=BOLD,
        style=ITALIC,
    )

    _draw_font_variants(canvas, "Roboto")

    await probe.redraw("Roboto font variants should be rendered")
    assert_reference(probe, "roboto_font_variants", threshold=0.04)


@pytest.mark.xfail(
    condition=os.environ.get("RUNNING_IN_CI") != "true",
    reason="Canvas tests are unstable outside of CI. Manual inspection may be required",
)
async def test_recursive_font_variants(canvas, probe):
    """Recursive font can be rendered in normal, bold, italic, and bold-italic."""
    Font.register("Recursive", "resources/fonts/Recursive-VF.ttf")
    Font.register("Recursive", "resources/fonts/Recursive-VF.ttf", weight=BOLD)
    Font.register("Recursive", "resources/fonts/Recursive-VF.ttf", style=ITALIC)
    Font.register(
        "Recursive",
        "resources/fonts/Recursive-VF.ttf",
        weight=BOLD,
        style=ITALIC,
    )

    _draw_font_variants(canvas, "Recursive")

    await probe.redraw("Recursive font variants should be rendered")
    assert_reference(probe, "recursive_font_variants", threshold=0.04)


async def test_draw_image_at_point(canvas, probe):
    """Images can be drawn at a point."""

    image = TogaImage("resources/sample.png")
    canvas.begin_path()
    canvas.draw_image(image, 10, 10)

    await probe.redraw("Image should be drawn")
    assert_reference(probe, "draw_image", threshold=0.05)


async def test_draw_image_in_rect(canvas, probe):
    """Images can be drawn in a rectangle."""

    image = TogaImage("resources/sample.png")
    canvas.begin_path()
    canvas.translate(82, 46)
    canvas.rotate(-pi / 6)
    canvas.translate(-82, -46)
    canvas.draw_image(image, 10, 10, 72, 144)
    canvas.rect(10, 10, 72, 144)
    canvas.stroke(stroke_style=REBECCAPURPLE)

    await probe.redraw("Image should be drawn")
    assert_reference(probe, "draw_image_in_rect", threshold=0.05)


async def test_miter_join(canvas, probe):
    """Lines are joined with a miter, down to about 11.5º."""

    def draw_angle(canvas, angle, x):
        height = 110
        line_width = 15
        angle = angle * pi / 180
        half_width = height * tan(angle / 2)

        with canvas.state():
            # Translate to the vertex
            canvas.translate(x, 85)

            canvas.begin_path()
            canvas.move_to(half_width, height)
            canvas.line_to(0, 0)
            canvas.line_to(-half_width, height)

            canvas.stroke(line_width=line_width)
            canvas.stroke(stroke_style=REBECCAPURPLE, line_width=2)

    # Left two should be mitered, right two should be beveled.
    # (Windows and Qt don't bevel, they just start truncating the miter.)
    for i, angle in enumerate([15, 12, 11, 8]):
        x = 30 + i * 50
        draw_angle(canvas, angle, x)

    await probe.redraw("Image should be drawn")
    assert_reference(probe, "miter_join", threshold=0.025)


class RectDrawer:
    SIDE = 40
    GAP = 15

    def __init__(self):
        self.x = self.y = self.GAP

    def draw(self, canvas):
        with canvas.stroke(), canvas.fill():
            canvas.rect(self.x, self.y, self.SIDE, self.SIDE)

        self.x += self.SIDE + self.GAP
        if self.x >= 150:
            self.x = self.GAP
            self.y += self.SIDE + self.GAP


@pytest.mark.parametrize("restore_method", [state_context_manager, save_and_restore])
async def test_attributes(canvas, probe, restore_method):
    """Context attributes can be set and restored."""
    rect = RectDrawer()

    # 1. Black on black
    rect.draw(canvas)

    canvas.fill_style = CORNFLOWERBLUE
    canvas.stroke_style = REBECCAPURPLE
    canvas.line_width = 4
    canvas.line_dash = [2, 2]

    # 2. Purple on blue
    rect.draw(canvas)

    with restore_method(canvas):
        canvas.fill_style = GOLDENROD
        canvas.stroke_style = RED
        canvas.line_width = 8
        canvas.line_dash = [5, 1]

        # 3. Red on goldenrod
        rect.draw(canvas)

        with restore_method(canvas):
            canvas.fill_style = RED
            canvas.stroke_style = CORNFLOWERBLUE
            canvas.line_width = 3
            canvas.line_dash = []

            # 4. Blue on red
            rect.draw(canvas)

        # 5. Restore to red on goldenrod
        rect.draw(canvas)

        with restore_method(canvas):
            canvas.fill_style = CORNFLOWERBLUE
            canvas.stroke_style = BLACK
            canvas.line_width = 5
            canvas.line_dash = [1, 4]

            # 6. Black on blue
            rect.draw(canvas)

        # 7. Restore to red on goldenrod
        rect.draw(canvas)

    # 8. Restore to purple on blue
    rect.draw(canvas)

    await probe.redraw("Image should be drawn")
    assert_reference(probe, "attributes")


async def test_state_parameters(canvas, probe):
    """Context attributes can be set via parameters to state()."""
    # Draw the same image as test_attributes above.
    rect = RectDrawer()

    # 1. Black on black
    rect.draw(canvas)

    canvas.fill_style = CORNFLOWERBLUE
    canvas.stroke_style = REBECCAPURPLE
    canvas.line_width = 4
    canvas.line_dash = [2, 2]

    # 2. Purple on blue
    rect.draw(canvas)

    with canvas.state(
        fill_style=GOLDENROD,
        stroke_style=RED,
        line_width=8,
        line_dash=[5, 1],
    ):
        # 3. Red on goldenrod
        rect.draw(canvas)

        with canvas.state(
            fill_style=RED,
            stroke_style=CORNFLOWERBLUE,
            line_width=3,
            line_dash=[],
        ):
            # 4. Blue on red
            rect.draw(canvas)

        # 5. Restore to red on goldenrod
        rect.draw(canvas)

        with canvas.state(
            fill_style=CORNFLOWERBLUE,
            stroke_style=BLACK,
            line_width=5,
            line_dash=[1, 4],
        ):
            # 6. Black on blue
            rect.draw(canvas)

        # 7. Restore to red on goldenrod
        rect.draw(canvas)

    # 8. Restore to purple on blue
    rect.draw(canvas)

    await probe.redraw("Image should be drawn")
    assert_reference(probe, "attributes", threshold=0.02)
