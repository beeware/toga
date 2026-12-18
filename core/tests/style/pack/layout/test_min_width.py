import pytest
from travertino.size import at_least

from toga.style.pack import COLUMN, NONE, ROW, Pack

from ..utils import ExampleNode, ExampleViewport


@pytest.mark.parametrize(
    "min_width, widths, root_min_width",
    [
        # By default, a widget is at least as wide as its content, so the column and the
        # row are wider than the viewport.
        (NONE, (300, 300, 300, 50), 670),
        # With a min_width, a widget in a column takes the column's width, and flexible
        # widgets share the row. A widget without flex keeps its content's width.
        (0, (200, 65, 65, 50), 70),
    ],
)
def test_min_width(min_width, widths, root_min_width):
    """A min_width lets a widget be narrower than its content."""
    widgets = [
        ExampleNode(name, style=Pack(min_width=min_width, flex=flex), size=(width, 20))
        for name, flex, width in [
            ("selection", 0, at_least(300)),
            ("back", 1, at_least(300)),
            ("favorite", 1, at_least(300)),
            ("icon", 0, at_least(50)),
        ]
    ]
    root = ExampleNode(
        "root",
        style=Pack(direction=COLUMN),
        children=[
            widgets[0],
            ExampleNode("row", style=Pack(direction=ROW, gap=10), children=widgets[1:]),
        ],
    )

    root.style.layout(ExampleViewport(200, 480))

    assert tuple(widget.layout.content_width for widget in widgets) == widths
    assert root.layout.min_width == root_min_width
