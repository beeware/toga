from math import ceil

import pytest
from travertino.size import at_least

from toga.style.pack import COLUMN, ROW, Pack

from ..utils import ExampleNode, ExampleViewport


@pytest.mark.parametrize(
    "box_style, label_style, size, min_width",
    [
        # In a column, text wraps to the width of the column. That width is fractional
        # (401 / 2), so it must be rounded before the height is measured.
        ({"direction": COLUMN, "flex": 1}, {}, (200, 60), 0),
        # Text wraps to an explicit width.
        ({"direction": COLUMN, "flex": 1}, {"width": 100}, (100, 100), 100),
        # If the width of the column depends on its content, text doesn't wrap.
        ({"direction": COLUMN}, {}, (401, 20), 401),
        # In a row, text doesn't wrap, even if it has a flex value.
        ({"direction": ROW, "flex": 1}, {}, (401, 20), 401),
        ({"direction": ROW, "flex": 1}, {"flex": 1}, (401, 20), 401),
    ],
)
def test_height_for_width(box_style, label_style, size, min_width):
    """If content wraps, its height depends on its width."""
    label = ExampleNode("label", style=Pack(**label_style), size=(at_least(401), 20))
    label.intrinsic.height_for_width = lambda width: ceil(401 / width) * 20

    empty = (at_least(0), at_least(0))
    root = ExampleNode(
        "root",
        style=Pack(direction=ROW),
        children=[
            ExampleNode("box", style=Pack(**box_style), size=empty, children=[label]),
            ExampleNode("spacer", style=Pack(flex=1), size=empty),
        ],
    )

    root.style.layout(ExampleViewport(401, 480))

    assert (label.layout.content_width, label.layout.content_height) == size
    assert root.layout.min_width == min_width
