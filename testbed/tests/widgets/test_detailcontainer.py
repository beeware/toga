from unittest.mock import Mock

import pytest

import toga
from toga.style.pack import Pack

from ..conftest import skip_on_platforms
from .probe import get_probe

if toga.platform.current_platform not in {"iOS", "android"}:
    pytest.skip(
        "DetailContainer is not yet implemented on this platform",
        allow_module_level=True,
    )


@pytest.fixture
async def context():
    return toga.DetailedList(
        data=[{"title": f"Item {i}", "subtitle": ""} for i in range(100)],
        style=Pack(flex=1),
    )


@pytest.fixture
async def widget(context):
    return toga.DetailContainer(context=context, style=Pack(flex=1))


async def test_show_and_hide_detail(widget, probe, context):
    """Selecting an item shows the detail; going back clears the selection, but keeps
    the context's scroll position."""
    context_probe = get_probe(context)

    def show_detail(widget, selection, **kwargs):
        widget.detail_title = selection.title

    on_show_detail = Mock(side_effect=show_detail)
    on_hide_detail = Mock()
    widget.on_show_detail = on_show_detail
    widget.on_hide_detail = on_hide_detail

    # Hide the navigation bar, as a plain Window does.
    probe.set_navigation_bar_hidden(True)
    try:
        await probe.wait_for_navigation("Navigation bar has been hidden")
        # Scroll to near the end of the list, and select an item.
        context.scroll_to_bottom()
        await context_probe.wait_for_scroll_completion()
        await context_probe.select_row(98)
        scroll_position = context_probe.scroll_position
        assert scroll_position > 0
        await probe.wait_for_navigation("Detail has been shown")

        on_show_detail.assert_called_once_with(widget, selection=context.data[98])
        probe.assert_detail_shown(widget.detail)
        assert probe.detail_title == "Item 98"
        # The navigation bar is shown, so the user can go back.
        assert not probe.navigation_bar_hidden

        # The title and the detail widget can be changed while the detail is shown.
        widget.detail_title = "New title"
        new_detail = toga.Box()
        widget.detail = new_detail
        await probe.redraw("Detail title and widget have been changed")
        assert probe.detail_title == "New title"
        probe.assert_detail_shown(new_detail)

        # Go back to the context.
        probe.go_back()
        await probe.wait_for_navigation("Returned from the detail")

        on_hide_detail.assert_called_once_with(widget)
        assert context.selection is None
        assert context_probe.scroll_position == scroll_position
        # The navigation bar is hidden again.
        assert probe.navigation_bar_hidden
    finally:
        probe.set_navigation_bar_hidden(False)


async def test_show_detail_manually(widget, probe):
    """The detail can be shown by calling show_detail(), with a context that has no
    on_select handler."""
    on_hide_detail = Mock()
    widget.on_hide_detail = on_hide_detail
    widget.context = toga.Box()

    widget.show_detail("selection")
    await probe.wait_for_navigation("Detail has been shown")
    probe.assert_detail_shown(widget.detail)

    probe.go_back()
    await probe.wait_for_navigation("Returned from the detail")
    on_hide_detail.assert_called_once_with(widget)


async def test_nested_detail(widget, probe):
    """A detail can be a DetailContainer itself, so details can be shown from details;
    going back returns through each level in turn."""
    on_hide_detail = Mock()
    containers = [widget]

    def show_detail(container, selection, **kwargs):
        container.detail_title = f"Level {selection}"
        container.detail = toga.DetailContainer(
            context=toga.Box(),
            on_show_detail=show_detail,
            on_hide_detail=on_hide_detail,
        )
        containers.append(container.detail)

    widget.context = toga.Box()
    widget.on_show_detail = show_detail
    widget.on_hide_detail = on_hide_detail

    for level in range(1, 4):
        containers[-1].show_detail(level)
        await probe.wait_for_navigation(f"Level {level} has been shown")
        probe.assert_detail_shown(containers[-1])
        assert probe.detail_title == f"Level {level}"

    for level in range(3, 0, -1):
        on_hide_detail.reset_mock()
        probe.go_back()
        await probe.wait_for_navigation(f"Returned from level {level}")
        on_hide_detail.assert_called_once_with(containers[level - 1])
        if level > 1:
            probe.assert_detail_shown(containers[level - 1])
            assert probe.detail_title == f"Level {level - 1}"
    probe.assert_detail_hidden()


@pytest.mark.parametrize("replace_scaffold", [False, True])
async def test_replace_window_content(
    main_window, widget, probe, context, replace_scaffold
):
    """Replacing the window's content while the detail is shown leaves no detail page
    behind."""
    on_hide_detail = Mock()
    widget.on_hide_detail = on_hide_detail
    await get_probe(context).select_row(0)
    await probe.wait_for_navigation("Detail has been shown")

    scaffold = main_window.scaffold
    new_content = toga.Box()
    try:
        if replace_scaffold:
            main_window.content = toga.Scaffold(new_content)
        else:
            main_window.content = new_content
        await get_probe(new_content).redraw("Window content has been replaced")

        on_hide_detail.assert_called_once_with(widget)
        probe.assert_detail_hidden()
    finally:
        main_window.content = scaffold


async def test_detail_indicator(widget, probe, context):
    """The context shows a disclosure arrow only while it's the context."""
    skip_on_platforms("android", reason="Android lists don't show disclosure arrows")
    assert probe.has_detail_indicator(context)

    widget.context = None
    await probe.redraw("Context has been removed")
    assert not probe.has_detail_indicator(context)
