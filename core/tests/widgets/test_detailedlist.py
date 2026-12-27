from unittest.mock import Mock

import pytest

import toga
from toga.colors import rgb
from toga.sources import ListSource
from toga.style.pack import Pack
from toga_dummy.utils import (
    assert_action_not_performed,
    assert_action_performed,
    assert_action_performed_with,
)


@pytest.fixture
def on_select_handler():
    return Mock()


@pytest.fixture
def on_refresh_handler():
    return Mock(return_value=None)


@pytest.fixture
def on_primary_action_handler():
    return Mock()


@pytest.fixture
def on_secondary_action_handler():
    return Mock()


@pytest.fixture
def source():
    return ListSource(
        accessors=["key", "value", "icon"],
        data=[
            {"key": "first", "value": 111, "other": "aaa"},
            {"key": "second", "value": 222, "other": "bbb"},
            {"key": "third", "value": 333, "other": "ccc"},
        ],
    )


@pytest.fixture
def detailedlist(
    source,
    on_select_handler,
    on_refresh_handler,
    on_primary_action_handler,
    on_secondary_action_handler,
):
    return toga.DetailedList(
        accessors=["key", "value", "icon"],
        data=source,
        on_select=on_select_handler,
        on_refresh=on_refresh_handler,
        on_primary_action=on_primary_action_handler,
        on_secondary_action=on_secondary_action_handler,
    )


def test_detailedlist_created():
    """A minimal DetailedList can be created."""
    detailedlist = toga.DetailedList()
    assert detailedlist._impl.interface == detailedlist
    assert_action_performed(detailedlist, "create DetailedList")

    assert len(detailedlist.data) == 0
    assert detailedlist.accessors == ("title", "subtitle", "icon")
    assert detailedlist.missing_value == ""
    assert detailedlist.on_select._raw is None
    assert detailedlist.on_refresh._raw is None
    assert detailedlist.on_primary_action._raw is None
    assert detailedlist.on_secondary_action._raw is None
    assert detailedlist._primary_action == "Delete"
    assert detailedlist._secondary_action == "Action"

    assert_action_performed_with(detailedlist, "refresh enabled", enabled=False)
    assert_action_performed_with(detailedlist, "primary action enabled", enabled=False)
    assert_action_performed_with(
        detailedlist, "secondary action enabled", enabled=False
    )


def test_create_with_values(
    source,
    on_select_handler,
    on_refresh_handler,
    on_primary_action_handler,
    on_secondary_action_handler,
):
    """A DetailedList can be created with initial values."""
    detailedlist = toga.DetailedList(
        id="foobar",
        data=source,
        accessors=("key", "value", "icon"),
        missing_value="Boo!",
        on_select=on_select_handler,
        on_refresh=on_refresh_handler,
        primary_action="Primary",
        on_primary_action=on_primary_action_handler,
        secondary_action="Secondary",
        on_secondary_action=on_secondary_action_handler,
        alt_label="A description",
        # A style property
        width=256,
    )
    assert detailedlist._impl.interface == detailedlist
    assert_action_performed(detailedlist, "create DetailedList")

    assert detailedlist.id == "foobar"
    assert len(detailedlist.data) == 3
    assert detailedlist.accessors == ("key", "value", "icon")
    assert detailedlist.missing_value == "Boo!"
    assert detailedlist.on_select._raw == on_select_handler
    assert detailedlist.on_refresh._raw == on_refresh_handler
    assert detailedlist.on_primary_action._raw == on_primary_action_handler
    assert detailedlist.on_secondary_action._raw == on_secondary_action_handler
    assert detailedlist._primary_action == "Primary"
    assert detailedlist._secondary_action == "Secondary"
    assert detailedlist.alt_label == "A description"
    assert detailedlist.style.width == 256

    assert_action_performed_with(detailedlist, "refresh enabled", enabled=True)
    assert_action_performed_with(detailedlist, "primary action enabled", enabled=True)
    assert_action_performed_with(detailedlist, "secondary action enabled", enabled=True)


def test_disable_no_op(detailedlist):
    """DetailedList doesn't have a disabled state."""
    # Enabled by default
    assert detailedlist.enabled

    # Try to disable the widget
    detailedlist.enabled = False

    # Still enabled.
    assert detailedlist.enabled


def test_focus_noop(detailedlist):
    """Focus is a no-op."""

    detailedlist.focus()
    assert_action_not_performed(detailedlist, "focus")


@pytest.mark.parametrize(
    "data, all_attributes, extra_attributes",
    [
        # List of lists
        (
            [
                ["Alice", 123, "icon1"],
                ["Bob", 234, "icon2"],
                ["Charlie", 345, "icon3"],
            ],
            True,
            False,
        ),
        # List of tuples
        (
            [
                ("Alice", 123, "icon1"),
                ("Bob", 234, "icon2"),
                ("Charlie", 345, "icon3"),
            ],
            True,
            False,
        ),
        # List of dictionaries
        (
            [
                {"key": "Alice", "value": 123, "icon": "icon1", "extra": "extra1"},
                {"key": "Bob", "value": 234, "icon": "icon2", "extra": "extra2"},
                {"key": "Charlie", "value": 345, "icon": "icon3", "extra": "extra3"},
            ],
            True,
            True,
        ),
        # List of bare data
        (
            [
                "Alice",
                1234,
                "Charlie",
            ],
            False,
            False,
        ),
    ],
)
def test_set_data(
    detailedlist,
    on_select_handler,
    data,
    all_attributes,
    extra_attributes,
):
    """Data can be set from a variety of sources."""

    # The selection hasn't changed yet.
    on_select_handler.assert_not_called()

    # The implementation is a listener on the data
    old_data = detailedlist.data
    assert detailedlist._impl in old_data.listeners

    # Change the data
    detailedlist.data = data

    # The implementation is not a listener on the old data
    assert detailedlist._impl not in old_data.listeners

    # The implementation is a listener on the new data
    assert detailedlist._impl in detailedlist.data.listeners

    # This triggered the select handler
    on_select_handler.assert_called_once_with(detailedlist)

    # A ListSource has been constructed
    assert isinstance(detailedlist.data, ListSource)
    assert len(detailedlist.data) == 3

    # The accessors are mapped in order.
    assert detailedlist.data[0].key == "Alice"
    assert detailedlist.data[2].key == "Charlie"

    if all_attributes:
        assert detailedlist.data[1].key == "Bob"

        assert detailedlist.data[0].value == 123
        assert detailedlist.data[1].value == 234
        assert detailedlist.data[2].value == 345

        assert detailedlist.data[0].icon == "icon1"
        assert detailedlist.data[1].icon == "icon2"
        assert detailedlist.data[2].icon == "icon3"
    else:
        assert detailedlist.data[1].key == 1234

    if extra_attributes:
        assert detailedlist.data[0].extra == "extra1"
        assert detailedlist.data[1].extra == "extra2"
        assert detailedlist.data[2].extra == "extra3"


@pytest.mark.parametrize(
    "value, text",
    [
        ("first", "first"),
        (111, "111"),
        # Only the first line is shown, whatever the line break
        ("first\nsecond", "first"),
        ("first\r\nsecond", "first"),
        ("first\rsecond", "first"),
        ("\nsecond", ""),
        ("", ""),
        # None is shown as the missing value
        (None, "Boo!"),
    ],
)
def test_row_text(value, text):
    """The title and subtitle of a row are the first line of its values as text."""
    detailedlist = toga.DetailedList(
        accessors=("key", "value", "icon"),
        missing_value="Boo!",
        data=[{"key": value, "value": value}],
    )
    row = detailedlist.data[0]

    assert detailedlist._title(row) == text
    assert detailedlist._subtitle(row) == text


def test_row_missing_attributes():
    """A row without the accessor attributes shows the first line of the missing
    value, and no icon."""
    detailedlist = toga.DetailedList(
        accessors=("key", "value", "icon"),
        missing_value="Boo!\nBoo!",
        data=[{"other": "aaa"}],
    )
    row = detailedlist.data[0]

    assert detailedlist._title(row) == "Boo!"
    assert detailedlist._subtitle(row) == "Boo!"
    assert detailedlist._icon(row) is None


@pytest.mark.parametrize("value", ["path/to/icon", 42, object()])
def test_row_icon_not_an_icon(value):
    """A row whose icon accessor isn't an Icon has no icon."""
    detailedlist = toga.DetailedList(
        accessors=("key", "value", "icon"),
        data=[{"key": "first", "value": 111, "icon": value}],
    )

    assert detailedlist._icon(detailedlist.data[0]) is None


def test_row_values(app):
    """The title, subtitle and icon of a row come from their own accessors."""
    icon = toga.Icon("path/to/icon")
    detailedlist = toga.DetailedList(
        accessors=("key", "value", "icon"),
        data=[{"key": "first", "value": 111, "icon": icon}],
    )
    row = detailedlist.data[0]

    assert detailedlist._title(row) == "first"
    assert detailedlist._subtitle(row) == "111"
    assert detailedlist._icon(row) is icon


A, B, C, D = (rgb(shade, shade, shade) for shade in [0xAA, 0xBB, 0xCC, 0xDD])


@pytest.mark.parametrize(
    "row_styles, classes, row, title, subtitle",
    [
        # With no styles, an app can use "classes" for any data of its own
        (None, ["yoga", "pilates"], None, (None, None), (None, None)),
        # A class only applies to rows with that class
        ({"danger": Pack(background_color=C)}, None, None, (None, None), (None, None)),
        (
            {"danger": Pack(background_color=C)},
            "other",
            None,
            (None, None),
            (None, None),
        ),
        ({"danger": Pack(background_color=C)}, "danger", C, (None, None), (None, None)),
        # An element's own style is used with the row's
        (
            {
                None: Pack(background_color=B),
                "danger": {
                    None: Pack(background_color=C),
                    "subtitle": Pack(background_color=D),
                },
            },
            "danger",
            C,
            (None, None),
            (None, D),
        ),
        # A class that styles the row doesn't replace an element's own style
        (
            {
                None: {
                    None: Pack(background_color=B),
                    "subtitle": Pack(background_color=C),
                },
                "danger": Pack(background_color=D),
            },
            "danger",
            D,
            (None, None),
            (None, C),
        ),
        # The row's color is inherited by any element that doesn't have its own
        (
            {None: {None: Pack(color=A), "subtitle": Pack(color=B)}},
            None,
            None,
            (A, None),
            (B, None),
        ),
        # Later classes win, whatever their order in the row. Styles for every row are
        # applied before any class.
        (
            {
                "one": Pack(color=A, background_color=A),
                "two": Pack(color=B),
                None: Pack(color=C, background_color=C),
            },
            "two one",
            A,
            (B, None),
            (B, None),
        ),
        # A transparent background is the same as no background
        (
            {
                None: Pack(background_color=B),
                "danger": Pack(background_color="transparent"),
            },
            "danger",
            None,
            (None, None),
            (None, None),
        ),
    ],
)
def test_row_styles(row_styles, classes, row, title, subtitle):
    """Rows are styled by the classes in their data."""
    detailedlist = toga.DetailedList(
        data=[{"title": "first", "classes": classes}], row_styles=row_styles
    )
    data = detailedlist.data[0]

    assert detailedlist._colors(data)[1] == row
    assert detailedlist._colors(data, "title") == title
    assert detailedlist._colors(data, "subtitle") == subtitle


def test_row_styles_unknown_element():
    """Only the title and subtitle of a row can be styled separately."""
    with pytest.raises(
        ValueError,
        match=r"Unknown row element 'color'; must be None, 'title' or 'subtitle'",
    ):
        toga.DetailedList(row_styles={"danger": {"color": "red"}})


def test_selection(detailedlist, on_select_handler):
    """The current selection can be retrieved."""
    # Selection is initially empty
    assert detailedlist.selection is None
    on_select_handler.assert_not_called()

    # Select an item
    detailedlist._impl.simulate_selection(1)

    # Selection returns a single row
    assert detailedlist.selection == detailedlist.data[1]

    # Selection handler was triggered
    on_select_handler.assert_called_once_with(detailedlist)


def test_refresh(detailedlist, on_refresh_handler):
    """Completion of a refresh event triggers the cleanup handler."""
    # Stimulate a refresh.
    detailedlist._impl.stimulate_refresh()

    # refresh handler was invoked
    on_refresh_handler.assert_called_once_with(detailedlist)

    # The post-refresh handler was invoked on the backend
    assert_action_performed_with(
        detailedlist,
        "after on refresh",
        widget=detailedlist,
        result=None,
    )


def test_scroll_to_top(detailedlist):
    """A DetailedList can be scrolled to the top."""
    detailedlist.scroll_to_top()

    assert_action_performed_with(detailedlist, "scroll to row", row=0)


@pytest.mark.parametrize(
    "row, effective",
    [
        # Positive index
        (0, 0),
        (2, 2),
        # Greater index than available rows
        (10, 3),
        # Negative index
        (-1, 2),
        (-3, 0),
        # Greater negative index than available rows
        (-10, 0),
    ],
)
def test_scroll_to_row(detailedlist, row, effective):
    """A DetailedList can be scrolled to a specific row."""
    detailedlist.scroll_to_row(row)

    assert_action_performed_with(detailedlist, "scroll to row", row=effective)


def test_scroll_to_row_no_data(detailedlist):
    """If there's no data, scrolling is a no-op."""
    detailedlist.data.clear()

    detailedlist.scroll_to_row(5)

    assert_action_not_performed(detailedlist, "scroll to row")


def test_scroll_to_bottom(detailedlist):
    """A DetailedList can be scrolled to the top."""
    detailedlist.scroll_to_bottom()

    assert_action_performed_with(detailedlist, "scroll to row", row=2)
