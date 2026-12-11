from unittest.mock import Mock

import pytest

import toga
from toga_dummy.utils import (
    EventLog,
    assert_action_not_performed,
    assert_action_performed,
    assert_action_performed_with,
    attribute_value,
)


@pytest.fixture
def context():
    return toga.DetailedList(data=["first", "second", "third"])


@pytest.fixture
def detail():
    return toga.Box()


def test_widget_created():
    """A DetailContainer can be created with no arguments."""
    detail_container = toga.DetailContainer()
    assert detail_container._impl.interface == detail_container
    assert_action_performed(detail_container, "create DetailContainer")

    assert detail_container.context is None
    assert_action_performed_with(detail_container, "set context", widget=None)
    # An empty Box is used as the detail
    assert isinstance(detail_container.detail, toga.Box)
    assert_action_performed_with(
        detail_container, "set detail", widget=detail_container.detail._impl
    )
    assert detail_container.detail_title == "Details"
    assert detail_container.on_show_detail._raw is None
    assert detail_container.on_hide_detail._raw is None


def test_widget_created_with_values(context, detail):
    """A DetailContainer can be created with arguments."""
    on_show_detail = Mock()
    on_hide_detail = Mock()
    detail_container = toga.DetailContainer(
        id="foobar",
        context=context,
        detail=detail,
        detail_title="Item",
        on_show_detail=on_show_detail,
        on_hide_detail=on_hide_detail,
        # A style property
        width=256,
    )

    assert detail_container.id == "foobar"
    assert detail_container.context is context
    assert detail_container.detail is detail
    assert detail_container.detail_title == "Item"
    assert attribute_value(detail_container, "detail_title") == "Item"
    assert detail_container.on_show_detail._raw == on_show_detail
    assert detail_container.on_hide_detail._raw == on_hide_detail
    assert detail_container.style.width == 256

    # The context and detail have been passed to the implementation
    assert_action_performed_with(detail_container, "set context", widget=context._impl)
    assert_action_performed_with(detail_container, "set detail", widget=detail._impl)

    # The DetailContainer is now the context's on_select handler
    assert context.on_select._raw == detail_container._context_selected


def test_replace_context(context):
    """When the context is replaced, the old context stops being wired up."""
    detail_container = toga.DetailContainer(context=context)
    other = toga.DetailedList()

    detail_container.context = other
    assert detail_container.context is other
    assert other.on_select._raw == detail_container._context_selected
    assert context.on_select._raw is None
    assert_action_performed_with(detail_container, "set context", widget=other._impl)

    detail_container.context = None
    assert detail_container.context is None
    assert other.on_select._raw is None


def test_replace_detail(detail):
    """The detail can be replaced; clearing it installs an empty Box."""
    detail_container = toga.DetailContainer()

    detail_container.detail = detail
    assert detail_container.detail is detail
    assert_action_performed_with(detail_container, "set detail", widget=detail._impl)

    detail_container.detail = None
    assert isinstance(detail_container.detail, toga.Box)
    assert detail_container.detail is not detail


def test_show_detail(context):
    """Selecting an item in the context, or calling show_detail(), runs on_show_detail,
    then shows the detail. Leaving the detail runs on_hide_detail."""

    def show_detail(widget, selection, **kwargs):
        # The handler can set the title; the detail isn't shown until it completes.
        widget.detail_title = selection.title
        assert_action_not_performed(widget, "show detail")

    on_show_detail = Mock(side_effect=show_detail)
    on_hide_detail = Mock()
    detail_container = toga.DetailContainer(
        context=context, on_show_detail=on_show_detail, on_hide_detail=on_hide_detail
    )

    # Select an item in the context
    context._impl.simulate_selection(1)
    on_show_detail.assert_called_once_with(detail_container, selection=context.data[1])
    assert detail_container.detail_title == "second"
    assert_action_performed(detail_container, "show detail")

    # Leaving the detail clears the selection, so the item can be selected again
    detail_container._impl.simulate_hide_detail()
    assert_action_performed(context, "clear selection")
    on_hide_detail.assert_called_once_with(detail_container)

    # Clearing the selection doesn't show the detail
    on_show_detail.reset_mock()
    EventLog.reset()
    context._impl.simulate_selection(None)
    on_show_detail.assert_not_called()
    assert_action_not_performed(detail_container, "show detail")

    # A context with no on_select handler isn't wired up; the detail is shown by
    # calling show_detail().
    box = toga.Box()
    detail_container.context = box
    assert not hasattr(box, "on_select")
    speaker = Mock(title="Speaker")
    detail_container.show_detail(speaker)
    on_show_detail.assert_called_once_with(detail_container, selection=speaker)
    assert detail_container.detail_title == "Speaker"
    assert_action_performed(detail_container, "show detail")

    # Leaving the detail doesn't try to clear a selection
    on_hide_detail.reset_mock()
    detail_container._impl.simulate_hide_detail()
    on_hide_detail.assert_called_once_with(detail_container)

    detail_container.context = None
    assert not hasattr(box, "on_select")


@pytest.mark.parametrize("include_context", [True, False])
def test_assign_to_app_window_scaffold(app, context, detail, include_context):
    """Assigning the DetailContainer to an app, window and scaffold also assigns its
    context and detail."""
    window = toga.Window()
    scaffold = toga.Scaffold()
    detail_container = toga.DetailContainer(
        context=context if include_context else None, detail=detail
    )

    detail_container.app = app
    detail_container.window = window
    detail_container.scaffold = scaffold

    widgets = [context, detail] if include_context else [detail]
    for widget in widgets:
        assert widget.app is app
        assert widget.window is window
        assert widget.scaffold is scaffold

    # Replacing the context and detail removes the old ones from the app and window
    detail_container.context = None
    detail_container.detail = None
    for widget in widgets:
        assert widget.app is None
        assert widget.window is None
        assert widget.scaffold is None
