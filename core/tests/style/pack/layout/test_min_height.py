import pytest
from travertino.size import at_least

from toga.style.pack import COLUMN, NONE, Pack

from ..utils import ExampleNode, ExampleViewport


@pytest.mark.parametrize(
    "min_height, overflow, heights",
    [
        # By default, a widget is at least as tall as its content.
        (NONE, True, (300, 300)),
        # With a min_height, flexible widgets that support overflow share the column.
        (0, True, (100, 100)),
        # A widget that doesn't support overflow is never shorter than its content.
        (0, False, (300, 300)),
    ],
)
def test_min_height(min_height, overflow, heights):
    """A min_height lets a widget that supports overflow be shorter than its content."""
    widgets = [
        ExampleNode(
            name,
            style=Pack(min_height=min_height, flex=1),
            size=(at_least(10), at_least(300)),
            overflow=overflow,
        )
        for name in ["table", "webview"]
    ]
    root = ExampleNode("root", style=Pack(direction=COLUMN), children=widgets)

    root.style.layout(ExampleViewport(100, 200))

    assert tuple(widget.layout.content_height for widget in widgets) == heights


def test_min_height_taller_than_content():
    """A min_height taller than a box's content makes the box taller."""
    column = ExampleNode(
        "column",
        style=Pack(direction=COLUMN, min_height=300),
        children=[ExampleNode("label", style=Pack(), size=(at_least(20), 20))],
    )
    root = ExampleNode("root", style=Pack(direction=COLUMN), children=[column])

    root.style.layout(ExampleViewport(100, 100))

    assert column.layout.content_height == 300
