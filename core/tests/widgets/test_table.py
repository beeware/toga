from unittest.mock import Mock

import pytest

import toga
from toga.sources import AccessorColumn, ListSource, Source
from toga_dummy.utils import (
    assert_action_not_performed,
    assert_action_performed,
    assert_action_performed_with,
)


class CustomRow:
    def __init__(self, key, value, extra):
        self.key = key
        self.value = value
        self.extra = extra


class ReadonlySource(Source):
    def __init__(self, data):
        super().__init__()
        self._data = list(data)

    def __len__(self):
        return len(self._data)

    def __getitem__(self, index):
        return self._data[index]


@pytest.fixture
def on_select_handler():
    return Mock()


@pytest.fixture
def on_activate_handler():
    return Mock()


@pytest.fixture
def source():
    return ListSource(
        accessors=["key", "value"],
        data=[
            {"key": "first", "value": 111, "other": "aaa"},
            {"key": "second", "value": 222, "other": "bbb"},
            {"key": "third", "value": 333, "other": "ccc"},
        ],
    )


@pytest.fixture
def table(source, on_select_handler, on_activate_handler):
    return toga.Table(
        [
            AccessorColumn("Title", "key"),
            AccessorColumn("Value", "value"),
        ],
        data=source,
        on_select=on_select_handler,
        on_activate=on_activate_handler,
    )


def test_table_created():
    """A minimal Table can be created."""
    table = toga.Table(["First", "Second"])
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings == ["First", "Second"]
    assert [col.accessor for col in table.columns] == ["first", "second"]
    assert table.data.accessors == ["first", "second"]
    assert table.columns == [
        AccessorColumn("First", "first"),
        AccessorColumn("Second", "second"),
    ]
    assert not table.multiple_select
    assert table.show_headings
    assert table.missing_value == ""
    assert table.on_select._raw is None
    assert table.on_activate._raw is None


def test_table_created_explicit_show_headings():
    """A minimal Table can be created with show headings True."""
    table = toga.Table(["First", "Second"], show_headings=True)
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings == ["First", "Second"]
    assert [col.accessor for col in table.columns] == ["first", "second"]
    assert table.data.accessors == ["first", "second"]
    assert table.columns == [
        AccessorColumn("First", "first"),
        AccessorColumn("Second", "second"),
    ]
    assert not table.multiple_select
    assert table.show_headings
    assert table.missing_value == ""
    assert table.on_select._raw is None
    assert table.on_activate._raw is None


def test_table_created_explicit_show_headings_false():
    """A minimal Table can be created with show headings False."""
    table = toga.Table(["First", "Second"], show_headings=False)
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings is None
    assert [col.accessor for col in table.columns] == ["first", "second"]
    assert table.data.accessors == ["first", "second"]
    assert table.columns == [
        AccessorColumn("First", "first"),
        AccessorColumn("Second", "second"),
    ]
    assert not table.multiple_select
    assert not table.show_headings
    assert table.missing_value == ""
    assert table.on_select._raw is None
    assert table.on_activate._raw is None


def test_table_create_columns():
    """A Table can be created with column objects."""
    table = toga.Table(
        [
            AccessorColumn("First"),
            AccessorColumn("Second"),
        ]
    )
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings == ["First", "Second"]
    assert [col.accessor for col in table.columns] == ["first", "second"]
    assert table.data.accessors == ["first", "second"]
    assert table.columns == [
        AccessorColumn("First", "first"),
        AccessorColumn("Second", "second"),
    ]


def test_table_create_columns_with_accessors():
    """A Table can be created with column objects that supply accessors."""
    table = toga.Table(
        [
            AccessorColumn("First", "primus"),
            AccessorColumn("Second", "secundus"),
        ]
    )
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings == ["First", "Second"]
    assert [col.accessor for col in table.columns] == ["primus", "secundus"]
    assert table.data.accessors == ["primus", "secundus"]
    assert table.columns == [
        AccessorColumn("First", "primus"),
        AccessorColumn("Second", "secundus"),
    ]


def test_create_with_values(source, on_select_handler, on_activate_handler):
    """A Table can be created with initial values."""
    table = toga.Table(
        [AccessorColumn("First", "primus"), AccessorColumn("Second", "secondus")],
        id="foobar",
        data=source,
        multiple_select=True,
        on_select=on_select_handler,
        on_activate=on_activate_handler,
        missing_value="Boo!",
        alt_label="A description",
        # A style property
        width=256,
    )
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert table.id == "foobar"
    assert len(table.data) == 3
    assert table.headings == ["First", "Second"]
    assert [col.accessor for col in table.columns] == ["primus", "secondus"]
    assert table.data.accessors == ["key", "value"]
    assert table.columns == [
        AccessorColumn("First", "primus"),
        AccessorColumn("Second", "secondus"),
    ]
    assert table.multiple_select
    assert table.missing_value == "Boo!"
    assert table.on_select._raw == on_select_handler
    assert table.on_activate._raw == on_activate_handler
    assert table.alt_label == "A description"
    assert table.style.width == 256


def test_create_headerless():
    """A Table can be created with headerless columns."""
    table = toga.Table(
        [AccessorColumn(None, "primus"), AccessorColumn(None, "secondus")],
        show_headings=False,
    )
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings is None
    assert [col.accessor for col in table.columns] == ["primus", "secondus"]
    assert table.data.accessors == ["primus", "secondus"]
    assert table.columns == [
        AccessorColumn(None, "primus"),
        AccessorColumn(None, "secondus"),
    ]
    assert not table.show_headings


def test_create_headerless_show_headings():
    """A Table can be created with headerless columns and show_headings True."""
    table = toga.Table(
        [AccessorColumn(None, "primus"), AccessorColumn(None, "secondus")],
        show_headings=True,
    )
    assert table._impl.interface == table
    assert_action_performed(table, "create Table")

    assert len(table.data) == 0
    assert table.headings == ["", ""]
    assert [col.accessor for col in table.columns] == ["primus", "secondus"]
    assert table.data.accessors == ["primus", "secondus"]
    assert table.columns == [
        AccessorColumn(None, "primus"),
        AccessorColumn(None, "secondus"),
    ]
    assert table.show_headings


def test_create_columns_required():
    """A Table requires columns."""
    with pytest.raises(
        ValueError,
        match=r"Cannot create a table without columns",
    ):
        toga.Table()


def test_disable_no_op(table):
    """Table doesn't have a disabled state."""
    # Enabled by default
    assert table.enabled

    # Try to disable the widget
    table.enabled = False

    # Still enabled.
    assert table.enabled


@pytest.mark.parametrize(
    "data, all_attributes, extra_attributes",
    [
        # List of lists
        (
            [
                ["Alice", 123, "extra1"],
                ["Bob", 234, "extra2"],
                ["Charlie", 345, "extra3"],
            ],
            True,
            False,
        ),
        # List of tuples
        (
            [
                ("Alice", 123, "extra1"),
                ("Bob", 234, "extra2"),
                ("Charlie", 345, "extra3"),
            ],
            True,
            False,
        ),
        # List of dictionaries
        (
            [
                {"key": "Alice", "value": 123, "extra": "extra1"},
                {"key": "Bob", "value": 234, "extra": "extra2"},
                {"key": "Charlie", "value": 345, "extra": "extra3"},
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
        # No data
        (
            None,
            False,
            False,
        ),
        # List source
        (
            ListSource(
                accessors=["key", "value"],
                data=[
                    {"key": "Alice", "value": 123, "extra": "extra1"},
                    {"key": "Bob", "value": 234, "extra": "extra2"},
                    {"key": "Charlie", "value": 345, "extra": "extra3"},
                ],
            ),
            True,
            True,
        ),
        # Custom read-only source
        (
            ReadonlySource(
                data=[
                    CustomRow("Alice", 123, "extra1"),
                    CustomRow("Bob", 234, "extra2"),
                    CustomRow("Charlie", 345, "extra3"),
                ]
            ),
            True,
            True,
        ),
    ],
)
def test_create_data(data, all_attributes, extra_attributes):
    """Data can be created from a variety of sources."""

    table = toga.Table(
        [
            AccessorColumn("Title", "key"),
            AccessorColumn("Value", "value"),
        ],
        data=data,
    )

    # The implementation is a listener on the new data
    assert table._impl in table.data.listeners

    if not isinstance(data, Source):
        # A ListSource has been constructed
        assert isinstance(table.data, ListSource)
    else:
        # The data is passed directly
        assert table.data is data
    if data is not None:
        assert len(table.data) == 3
    else:
        assert len(table.data) == 0

    # The table's accessors are what we expect
    assert [col.accessor for col in table.columns] == ["key", "value"]

    # The source's accessors are what we expect, if it has them
    if isinstance(table.data, ListSource):
        assert table.data.accessors == ["key", "value"]

    # The accessors are mapped in order.
    if data is not None:
        assert table.data[0].key == "Alice"
        assert table.data[2].key == "Charlie"

    if all_attributes:
        assert table.data[1].key == "Bob"
        assert table.data[0].value == 123
        assert table.data[1].value == 234
        assert table.data[2].value == 345
    elif data is not None:
        assert table.data[1].key == 1234

    if extra_attributes:
        assert table.data[0].extra == "extra1"
        assert table.data[1].extra == "extra2"
        assert table.data[2].extra == "extra3"


@pytest.mark.parametrize(
    "data, all_attributes, extra_attributes",
    [
        # List of lists
        (
            [
                ["Alice", 123, "extra1"],
                ["Bob", 234, "extra2"],
                ["Charlie", 345, "extra3"],
            ],
            True,
            False,
        ),
        # List of tuples
        (
            [
                ("Alice", 123, "extra1"),
                ("Bob", 234, "extra2"),
                ("Charlie", 345, "extra3"),
            ],
            True,
            False,
        ),
        # List of dictionaries
        (
            [
                {"key": "Alice", "value": 123, "extra": "extra1"},
                {"key": "Bob", "value": 234, "extra": "extra2"},
                {"key": "Charlie", "value": 345, "extra": "extra3"},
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
        # No data
        (
            None,
            False,
            False,
        ),
        # List source
        (
            ListSource(
                accessors=["key", "value"],
                data=[
                    {"key": "Alice", "value": 123, "extra": "extra1"},
                    {"key": "Bob", "value": 234, "extra": "extra2"},
                    {"key": "Charlie", "value": 345, "extra": "extra3"},
                ],
            ),
            True,
            True,
        ),
        # Custom read-only source
        (
            ReadonlySource(
                data=[
                    CustomRow("Alice", 123, "extra1"),
                    CustomRow("Bob", 234, "extra2"),
                    CustomRow("Charlie", 345, "extra3"),
                ]
            ),
            True,
            True,
        ),
    ],
)
def test_set_data(table, on_select_handler, data, all_attributes, extra_attributes):
    """Data can be set from a variety of sources."""

    # The selection hasn't changed yet.
    on_select_handler.assert_not_called()

    # The implementation is a listener on the data
    old_data = table.data
    assert table._impl in old_data.listeners

    # Change the data
    table.data = data

    # The implementation is not a listener on the old data
    assert table._impl not in old_data.listeners

    # The implementation is a listener on the new data
    assert table._impl in table.data.listeners

    # This triggered the select handler
    on_select_handler.assert_called_once_with(table)

    if not isinstance(data, Source):
        # A ListSource has been constructed
        assert isinstance(table.data, ListSource)
    else:
        # The data is passed directly
        assert table.data is data
    if data is not None:
        assert len(table.data) == 3
    else:
        assert len(table.data) == 0

    # The table's accessors are what we expect
    assert [col.accessor for col in table.columns] == ["key", "value"]

    # The source's accessors are what we expect, if it has them
    if isinstance(table.data, ListSource):
        assert table.data.accessors == ["key", "value"]

    # The accessors are mapped in order.
    if data is not None:
        assert table.data[0].key == "Alice"
        assert table.data[2].key == "Charlie"

    if all_attributes:
        assert table.data[1].key == "Bob"
        assert table.data[0].value == 123
        assert table.data[1].value == 234
        assert table.data[2].value == 345
    elif data is not None:
        assert table.data[1].key == 1234

    if extra_attributes:
        assert table.data[0].extra == "extra1"
        assert table.data[1].extra == "extra2"
        assert table.data[2].extra == "extra3"


def test_set_data_override_acessors(table, on_select_handler):
    """Setting data usually preserves accessors."""

    # The selection hasn't changed yet.
    on_select_handler.assert_not_called()

    # The implementation is a listener on the data
    old_data = table.data
    assert table._impl in old_data.listeners

    # Change the data
    table.data = ListSource(
        accessors=["key", "value", "extra"],
        data=[
            {"key": "Alice", "value": 123, "extra": "extra1"},
            {"key": "Bob", "value": 234, "extra": "extra2"},
            {"key": "Charlie", "value": 345, "extra": "extra3"},
        ],
    )

    # The implementation is not a listener on the old data
    assert table._impl not in old_data.listeners

    # The implementation is a listener on the new data
    assert table._impl in table.data.listeners

    # This triggered the select handler
    on_select_handler.assert_called_once_with(table)

    # The table's accessors have not changed
    assert [col.accessor for col in table.columns] == ["key", "value"]

    # But the source's accessors have changed
    assert table.data.accessors == ["key", "value", "extra"]

    # Change the data to a list
    table.data = [
        {"key": "Alice", "value": 123, "extra": "extra1"},
        {"key": "Bob", "value": 234, "extra": "extra2"},
        {"key": "Charlie", "value": 345, "extra": "extra3"},
    ]

    # The accessors have not changed
    assert [col.accessor for col in table.columns] == ["key", "value"]
    assert table.data.accessors == ["key", "value", "extra"]

    # Change the data to something without accessors
    table.data = ReadonlySource(
        data=[
            CustomRow("Alice", 123, "extra1"),
            CustomRow("Bob", 234, "extra2"),
            CustomRow("Charlie", 345, "extra3"),
        ]
    )

    # The table accessors have not changed
    assert [col.accessor for col in table.columns] == ["key", "value"]

    # but the data doesn't have accessors
    assert not hasattr(table.data, "accessors")

    # Change the data back to a list
    table.data = [
        {"key": "Alice", "value": 123, "extra": "extra1"},
        {"key": "Bob", "value": 234, "extra": "extra2"},
        {"key": "Charlie", "value": 345, "extra": "extra3"},
    ]

    # The table's accessors have not changed
    assert [col.accessor for col in table.columns] == ["key", "value"]

    # But the source's accessors have changed
    assert table.data.accessors == ["key", "value"]


def test_single_selection(table, on_select_handler):
    """The current selection can be retrieved."""
    # Selection is initially empty
    assert table.selection is None
    on_select_handler.assert_not_called()

    # Select an item
    table._impl.simulate_selection(1)

    # Selection returns a single row
    assert table.selection == table.data[1]

    # Selection handler was triggered
    on_select_handler.assert_called_once_with(table)


def test_multiple_selection(source, on_select_handler):
    """A multi-select table can have the selection retrieved."""
    table = toga.Table(
        ["Title", "Value"],
        data=source,
        multiple_select=True,
        on_select=on_select_handler,
    )
    # Selection is initially empty
    assert table.selection == []
    on_select_handler.assert_not_called()

    # Select an item
    table._impl.simulate_selection([0, 2])

    # Selection returns a list of rows
    assert table.selection == [table.data[0], table.data[2]]

    # Selection handler was triggered
    on_select_handler.assert_called_once_with(table)


def test_activation(table, on_activate_handler):
    """A row can be activated."""

    # Activate an item
    table._impl.simulate_activate(1)

    # Activate handler was triggered; the activated row is provided
    on_activate_handler.assert_called_once_with(table, row=table.data[1])


def test_scroll_to_top(table):
    """A table can be scrolled to the top."""
    table.scroll_to_top()

    assert_action_performed_with(table, "scroll to row", row=0)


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
def test_scroll_to_row(table, row, effective):
    """A table can be scrolled to a specific row."""
    table.scroll_to_row(row)

    assert_action_performed_with(table, "scroll to row", row=effective)


def test_scroll_to_row_no_data(table):
    """If there's no data, scrolling is a no-op."""
    table.data.clear()

    table.scroll_to_row(5)

    assert_action_not_performed(table, "scroll to row")


def test_scroll_to_bottom(table):
    """A table can be scrolled to the top."""
    table.scroll_to_bottom()

    assert_action_performed_with(table, "scroll to row", row=2)


def test_insert_column_object_by_index(table):
    """A column object can be inserted at a numerical index."""
    table.insert_column(1, AccessorColumn("New Column", "extra"))

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=1,
        column=AccessorColumn("New Column", "extra"),
    )
    assert table.headings == ["Title", "New Column", "Value"]
    assert [col.accessor for col in table.columns] == ["key", "extra", "value"]
    assert table.data.accessors == ["key", "value"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
        AccessorColumn("New Column", "extra"),
        AccessorColumn("Value", "value"),
    ]


def test_insert_column_heading_column_object_index(table):
    """A column can be inserted before another column object."""

    index_column = AccessorColumn("Value", "value")
    table.insert_column(index_column, "New Column")

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=1,
        column=AccessorColumn("New Column", "new_column"),
    )
    assert table.headings == ["Title", "New Column", "Value"]
    assert [col.accessor for col in table.columns] == ["key", "new_column", "value"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
        AccessorColumn("New Column", "new_column"),
        AccessorColumn("Value", "value"),
    ]


def test_insert_column_object_index_unknown_column(table):
    """If the insertion index accessor is unknown, an error is raised."""
    index_column = AccessorColumn("Unknown", "missing")
    with pytest.raises(ValueError, match=r"not in list"):
        table.insert_column(index_column, AccessorColumn("New Column", "extra"))


def test_insert_column_big_index(table):
    """A column can be inserted at an index bigger than the number of columns."""

    table.insert_column(100, AccessorColumn("New Column", "extra"))

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=2,
        column=AccessorColumn("New Column", "extra"),
    )
    assert table.headings == ["Title", "Value", "New Column"]
    assert [col.accessor for col in table.columns] == ["key", "value", "extra"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
        AccessorColumn("Value", "value"),
        AccessorColumn("New Column", "extra"),
    ]


def test_insert_column_negative_index(table):
    """A column can be inserted at a negative index."""

    table.insert_column(-2, AccessorColumn("New Column", "extra"))

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=0,
        column=AccessorColumn("New Column", "extra"),
    )
    assert table.headings == ["New Column", "Title", "Value"]
    assert [col.accessor for col in table.columns] == ["extra", "key", "value"]
    assert table.columns == [
        AccessorColumn("New Column", "extra"),
        AccessorColumn("Title", "key"),
        AccessorColumn("Value", "value"),
    ]


def test_insert_column_big_negative_index(table):
    """A column can be inserted at a negative index larger than the number of
    columns."""

    table.insert_column(-100, AccessorColumn("New Column", "extra"))

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=0,
        column=AccessorColumn("New Column", "extra"),
    )
    assert table.headings == ["New Column", "Title", "Value"]
    assert [col.accessor for col in table.columns] == ["extra", "key", "value"]
    assert table.columns == [
        AccessorColumn("New Column", "extra"),
        AccessorColumn("Title", "key"),
        AccessorColumn("Value", "value"),
    ]


def test_insert_column_no_accessor(table):
    """A column can be inserted with a default accessor."""

    table.insert_column(1, "New Column")

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=1,
        column=AccessorColumn("New Column", "new_column"),
    )
    assert table.headings == ["Title", "New Column", "Value"]
    assert [col.accessor for col in table.columns] == ["key", "new_column", "value"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
        AccessorColumn("New Column", "new_column"),
        AccessorColumn("Value", "value"),
    ]


def test_insert_column_no_headings(source):
    """A column can be inserted into a table with no headings."""
    table = toga.Table(
        [AccessorColumn(None, "key"), AccessorColumn(None, "value")],
        data=source,
        show_headings=False,
    )

    table.insert_column(1, AccessorColumn("New Column", "extra"))

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=1,
        column=AccessorColumn("New Column", "extra"),
    )
    assert table.headings is None
    assert [col.accessor for col in table.columns] == ["key", "extra", "value"]
    assert table.columns == [
        AccessorColumn(None, "key"),
        AccessorColumn("New Column", "extra"),
        AccessorColumn(None, "value"),
    ]


def test_insert_column_no_headings_missing_accessor(source):
    """A column object is mandatory when adding a column to a table with no headings."""
    table = toga.Table(
        [AccessorColumn(None, "key"), AccessorColumn(None, "value")],
        data=source,
        show_headings=False,
    )

    with pytest.raises(
        ValueError,
        match=r"Must specify a column object on a table without headings",
    ):
        table.insert_column(1, "New Column")


def test_append_column_object(table):
    """A column can be appended."""
    table.append_column(AccessorColumn("New Column", "extra"))

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=2,
        column=AccessorColumn("New Column", "extra"),
    )
    assert table.headings == ["Title", "Value", "New Column"]
    assert [col.accessor for col in table.columns] == ["key", "value", "extra"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
        AccessorColumn("Value", "value"),
        AccessorColumn("New Column", "extra"),
    ]


def test_append_column_str(table):
    """A column can be appended using a heading string."""
    table.append_column("New Column")

    # The column was added
    assert_action_performed_with(
        table,
        "insert column",
        index=2,
        column=AccessorColumn("New Column", "new_column"),
    )
    assert table.headings == ["Title", "Value", "New Column"]
    assert [col.accessor for col in table.columns] == ["key", "value", "new_column"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
        AccessorColumn("Value", "value"),
        AccessorColumn("New Column", "new_column"),
    ]


def test_remove_column_object(table):
    """A column can be removed by column object."""

    table.remove_column(AccessorColumn("Value", "value"))

    # The column was removed
    assert_action_performed_with(
        table,
        "remove column",
        index=1,
    )
    assert table.headings == ["Title"]
    assert [col.accessor for col in table.columns] == ["key"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
    ]


def test_remove_column_invalid_index(table):
    """If the index specified doesn't exist, an error is raised."""
    with pytest.raises(IndexError, match=r"list assignment index out of range"):
        table.remove_column(100)


def test_remove_column_index(table):
    """A column can be removed by index."""

    table.remove_column(1)

    # The column was removed
    assert_action_performed_with(
        table,
        "remove column",
        index=1,
    )
    assert table.headings == ["Title"]
    assert [col.accessor for col in table.columns] == ["key"]
    assert table.columns == [
        AccessorColumn("Title", "key"),
    ]


def test_remove_column_negative_index(table):
    """A column can be removed by index."""

    table.remove_column(-2)

    # The column was removed
    assert_action_performed_with(
        table,
        "remove column",
        index=0,
    )
    assert table.headings == ["Value"]
    assert [col.accessor for col in table.columns] == ["value"]
    assert table.columns == [
        AccessorColumn("Value", "value"),
    ]


def test_remove_column_no_headings(table):
    """A column can be removed when there are no headings."""
    table = toga.Table(
        [AccessorColumn(None, "primus"), AccessorColumn(None, "secondus")],
        show_headings=False,
    )

    table.remove_column(1)

    # The column was removed
    assert_action_performed_with(
        table,
        "remove column",
        index=1,
    )
    assert table.headings is None
    assert [col.accessor for col in table.columns] == ["primus"]
    assert table.columns == [
        AccessorColumn(None, "primus"),
    ]
