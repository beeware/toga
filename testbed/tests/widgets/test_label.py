import pytest

import toga
from toga.style.pack import COLUMN, PRE, PRE_WRAP

from .conftest import build_cleanup_test, skip_on_backends
from .properties import (  # noqa: F401
    test_alt_label,
    test_background_color,
    test_background_color_reset,
    test_background_color_transparent,
    test_color,
    test_color_reset,
    test_enabled,
    test_flex_horizontal_widget_size,
    test_focus_noop,
    test_font,
    test_font_attrs,
    test_text,
    test_text_align,
    test_text_width_change,
)


@pytest.fixture
async def widget():
    return toga.Label("hello, this is a label")


test_cleanup = build_cleanup_test(toga.Label, args=("hello, this is a label",))


@pytest.mark.parametrize(
    "alignment",
    ["left", "right", "justify", "center"],
)
async def test_multiline(widget, probe, alignment):
    """If the label contains multiline text, it resizes vertically."""
    # Bug #4315: check all alignments
    widget.style.text_align = alignment

    def make_lines(n):
        # Bug #4315: Ensure that at least one line is empty. It can't be the *last*
        # line, because that might be truncated in display calculations
        return "\n".join(
            ("" if i == 2 and n > 3 else f"This is line {i}") for i in range(n)
        )

    widget.text = make_lines(1)
    await probe.redraw("Label should be resized vertically")
    line_height = probe.height

    # Label should have a significant width.
    assert probe.width > 50

    # Empty text should not cause the widget to collapse.
    widget.text = ""
    await probe.redraw("Label text should be empty")
    assert probe.height == line_height
    # Label should have almost 0 width
    assert probe.width < 10

    widget.text = make_lines(2)
    await probe.redraw("Label text should be changed to 2 lines")
    assert probe.height == pytest.approx(line_height * 2, rel=0.1)
    line_spacing = probe.height - (line_height * 2)

    for n in range(3, 6):
        widget.text = make_lines(n)
        await probe.redraw(f"Label text should be changed to {n} lines")
        # Label height should reflect the number of lines
        assert probe.height == pytest.approx(
            (line_height * n) + (line_spacing * (n - 1)),
            rel=0.1,
        )
        # Label should have a significant width.
        assert probe.width > 50


async def test_wrap(widget, probe):
    """If white space is set to wrap, the label resizes vertically to fit its width."""
    skip_on_backends(
        "toga_cocoa",
        "toga_gtk",
        "toga_iOS",
        "toga_qt",
        "toga_textual",
        "toga_winforms",
    )
    widget.parent.style.direction = COLUMN
    await probe.redraw("Label should be on one line")
    line_height = probe.height

    widget.text = "hello, this is a label " * 20
    widget.style.white_space = PRE_WRAP
    await probe.redraw("Label should wrap to the width of its parent")
    assert probe.width == pytest.approx(widget.parent.layout.content_width, abs=1)
    assert probe.height > line_height * 1.5

    widget.style.white_space = PRE
    await probe.redraw("Label should not wrap")
    assert probe.height == pytest.approx(line_height, abs=1)
