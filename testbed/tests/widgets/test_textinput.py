from unittest.mock import Mock, call

import pytest

import toga
from toga.constants import CENTER
from toga.style import Pack
from toga.style.pack import RIGHT, SERIF

from ..data import TEXTS
from .conftest import build_cleanup_test
from .probe import get_probe
from .properties import (  # noqa: F401
    test_alt_label,
    test_background_color,
    test_background_color_reset,
    test_background_color_transparent,
    test_color,
    test_color_reset,
    test_enabled,
    test_flex_horizontal_widget_size,
    test_focus,
    test_font,
    test_font_attrs,
    test_placeholder,
    test_placeholder_color,
    test_placeholder_focus,
    test_readonly,
    test_readonly_focus,
    test_text_align,
)


@pytest.fixture
async def widget():
    return toga.TextInput(value="Hello")


@pytest.fixture
def verify_vertical_text_align():
    return CENTER


@pytest.fixture
def verify_font_sizes():
    # We can't verify font width inside the TextInput
    return False, True


@pytest.fixture
def verify_focus_handlers():
    return True


@pytest.fixture
def verify_focus_align():
    """Whether to test text alignment when the widget has focus"""
    return True


@pytest.fixture(params=["", "placeholder"])
async def placeholder(request, widget):
    widget.placeholder = request.param


test_cleanup = build_cleanup_test(toga.TextInput)


async def test_value_not_hidden(widget, probe):
    "Value should always be visible in a regular TextInput"
    assert not probe.value_hidden

    widget.value = ""
    await probe.redraw("Value changed from non-empty to empty")
    assert not probe.value_hidden

    widget.value = "something"
    await probe.redraw("Value changed from empty to non-empty")
    assert not probe.value_hidden


async def test_on_change_programmatic(widget, probe, on_change, focused, placeholder):
    "The on_change handler is triggered on programmatic changes"
    # Non-empty to non-empty
    widget.value = "This is new content."
    await probe.redraw("Value has been set programmatically")
    on_change.assert_called_once_with(widget)
    on_change.reset_mock()

    # Non-empty to empty
    widget.value = ""
    await probe.redraw("Value has been cleared programmatically")
    on_change.assert_called_once_with(widget)
    on_change.reset_mock()

    # Empty to non-empty
    widget.value = "And another thing"
    await probe.redraw("Value has been set programmatically")
    on_change.assert_called_once_with(widget)
    on_change.reset_mock()


async def test_on_change_user(widget, probe, on_change):
    "The on_change handler is triggered on user input"
    # This test simulates typing, so the widget must be focused.
    widget.focus()
    widget.value = ""
    on_change.reset_mock()

    for count, char in enumerate("Hello world", start=1):
        await probe.type_character(char)
        await probe.redraw(f"Typed {char!r}")

        # The number of events equals the number of characters typed.
        assert on_change.mock_calls == [call(widget)] * count
        expected = "Hello world"[:count]
        assert probe.value == expected
        assert widget.value == expected


async def test_on_change_user_after_initial_value(main_window):
    "User input triggers on_change after setting the initial value before mounting."
    old_content = main_window.content
    widget = toga.TextInput(value="Hello")
    on_change = Mock()
    widget.on_change = on_change

    try:
        main_window.content = toga.Box(children=[widget])
        probe = get_probe(widget)
        await probe.redraw("TextInput with initial value has been mounted")
        on_change.assert_not_called()

        widget.focus()
        probe.set_cursor_at_end()
        await probe.type_character("!")
        await probe.redraw("Typed into TextInput after initial value")

        on_change.assert_called_once_with(widget)
        assert widget.value == "Hello!"
        assert probe.value == "Hello!"
    finally:
        main_window.content = old_content


@pytest.mark.parametrize(
    "test_input",
    [
        '""',
        "''",
        "--",
        "---",
        'Humorless "test" input',
        "Can't 'bee' bothered",
        "Bee dashing--or fail miserably. --- No One Ever",
    ],
)
async def test_quote_dash_substitution_disabled(widget, probe, on_change, test_input):
    """Verify automatic smart quote and dash substitution are disabled"""
    widget.smart_quotes = False

    # This test simulates typing, so the widget must be focused.
    widget.focus()
    widget.value = ""
    on_change.reset_mock()

    for count, char in enumerate(test_input, start=1):
        await probe.type_character(char)
        await probe.redraw(f"Typed {char!r}")

        # The number of events equals the number of characters typed.
        assert on_change.mock_calls == [call(widget)] * count
        expected = test_input[:count]
        assert probe.value == expected
        assert widget.value == expected


async def test_smart_quotes_initial(widget, probe):
    """Smart quotes and dashes are enabled by default."""
    widget.focus()
    await probe.redraw("Widget focused")
    assert widget.smart_quotes is True
    if hasattr(probe, "assert_smart_quotes"):
        probe.assert_smart_quotes(True)


async def test_smart_quotes_toggle(widget, probe):
    """Smart quotes and dashes can be disabled and re-enabled."""
    widget.focus()
    await probe.redraw("Widget focused")

    widget.smart_quotes = False
    await probe.redraw("Smart quotes disabled")
    assert widget.smart_quotes is False
    if hasattr(probe, "assert_smart_quotes"):
        probe.assert_smart_quotes(False)

    widget.smart_quotes = True
    await probe.redraw("Smart quotes enabled")
    assert widget.smart_quotes is True
    if hasattr(probe, "assert_smart_quotes"):
        probe.assert_smart_quotes(True)


async def test_spell_checking_initial(widget, probe):
    """Spell checking is enabled by default."""
    widget.focus()
    await probe.redraw("Widget focused")
    assert widget.spell_checking is True
    if hasattr(probe, "assert_spell_checking"):
        probe.assert_spell_checking(True)


async def test_spell_checking_toggle(widget, probe):
    """Spell checking can be disabled and re-enabled at runtime."""
    widget.focus()
    await probe.redraw("Widget focused")
    widget.spell_checking = False
    await probe.redraw("Spell checking disabled")
    assert widget.spell_checking is False
    if hasattr(probe, "assert_spell_checking"):
        probe.assert_spell_checking(False)

    widget.spell_checking = True
    await probe.redraw("Spell checking enabled")
    assert widget.spell_checking is True
    if hasattr(probe, "assert_spell_checking"):
        probe.assert_spell_checking(True)


async def test_on_change_focus(widget, probe, on_change, focused, placeholder, other):
    """The on_change handler is not triggered by focus changes, even if they cause a
    placeholder to appear or disappear."""

    def toggle_focus():
        nonlocal focused
        if focused:
            other.focus()
            focused = False
        else:
            widget.focus()
            focused = True

    widget.value = ""
    on_change.assert_called_once_with(widget)
    on_change.reset_mock()
    toggle_focus()
    await probe.redraw(f"Value is empty; focus toggled to {focused}")
    on_change.assert_not_called()

    widget.value = "something"
    on_change.assert_called_once_with(widget)
    on_change.reset_mock()
    toggle_focus()
    await probe.redraw(f"Value is non-empty; focus toggled to {focused}")
    on_change.assert_not_called()


async def test_on_confirm(widget, probe):
    "The on_confirm handler is triggered when the user types Enter."
    # Install a handler, and give the widget focus.
    handler = Mock()
    widget.on_confirm = handler
    widget.focus()

    # Programmatic changes don't trigger the handler
    widget.value = "Hello"
    await probe.redraw("Value has been set")
    assert handler.call_count == 0

    for char in "Bye":
        await probe.type_character(char)
        await probe.redraw(f"Typed {char!r}")

        # The text hasn't been accepted
        assert handler.call_count == 0

    await probe.type_character("<esc>")
    await probe.redraw("Typed escape")

    # The text hasn't been accepted
    assert handler.call_count == 0

    await probe.type_character("\n")
    await probe.redraw("Typed newline")

    # The handler has been invoked
    handler.assert_called_once_with(widget)


async def test_validation(widget, probe):
    "Input is continuously validated"

    def even_sum_of_digits(text):
        total = 0
        for char in text:
            if char.isdigit():
                total = total + int(char)

        if total % 2 == 1:
            return "Non-even digits"
        else:
            return None

    widget.validators = [even_sum_of_digits]
    widget.value = "Test 1"
    widget.focus()

    await probe.redraw("Text is initially invalid (1)")
    assert not widget.is_valid

    widget.value = ""
    await probe.redraw("Cleared content; now valid (0)")
    assert widget.is_valid

    await probe.type_character("3")
    await probe.redraw("Typed a 3; now invalid (3)")
    assert not widget.is_valid

    await probe.type_character("1")
    await probe.redraw("Typed a 1; now valid (4)")
    assert widget.is_valid

    await probe.type_character("4")
    await probe.redraw("Typed a 4; still valid (8)")
    assert widget.is_valid

    await probe.type_character("3")
    await probe.redraw("Typed a 3; now invalid (11)")
    assert not widget.is_valid


async def test_text_value(widget, probe):
    "The text value displayed on a widget can be changed"
    for text in TEXTS:
        widget.value = text
        await probe.redraw(f"Widget value should be {str(text)!r}")

        assert widget.value == str(text).replace("\n", " ")
        assert probe.value == str(text).replace("\n", " ")


async def test_undo_redo(widget, probe):
    "The widget supports undo and redo."

    text_0 = str(widget.value)
    text_extra = " World!"
    text_1 = text_0 + text_extra

    widget.focus()
    probe.set_cursor_at_end()

    # type more text
    for char in text_extra:
        await probe.type_character(char)
    await probe.redraw(f"Widget value should be {text_1!r}")
    assert widget.value == text_1
    assert probe.value == text_1

    # undo
    expected_text = text_0 if probe.redo_available else ""
    await probe.undo()
    await probe.redraw(f"Widget value should be {expected_text!r}")
    assert widget.value == expected_text
    assert probe.value == expected_text

    # redo
    expected_text = text_1 if probe.redo_available else ""
    await probe.redo()
    await probe.redraw(f"Widget value should be {expected_text!r}")
    assert widget.value == expected_text
    assert probe.value == expected_text


async def test_no_event_on_initialization(widget, probe, on_change):
    "The widget doesn't fire events on initialization."
    # When the widget is created and added to a box, no on_change event is fired.
    parent = toga.Box(style=Pack(flex=1))
    parent.add(widget)
    on_change.assert_not_called()
    on_change.reset_mock()


async def test_no_event_on_style_change(widget, probe, on_change):
    "The widget doesn't fire on_change events on text style changes."
    # font changes
    widget.style.font_family = SERIF
    await probe.redraw("Font style has been changed")
    on_change.assert_not_called()
    on_change.reset_mock()

    # text alignment changes
    widget.style.text_align = RIGHT
    await probe.redraw("Text alignment has been changed")
    on_change.assert_not_called()
    on_change.reset_mock()

    # text color changes
    widget.style.color = "#0000FF"
    await probe.redraw("Text color has been changed")
    on_change.assert_not_called()
    on_change.reset_mock()


@pytest.mark.parametrize(
    "action, select, undo",
    [
        ("Undo", False, False),
        ("Redo", False, True),
        ("Cut", True, False),
        ("Paste", False, False),
    ],
)
async def test_edit_readonly_noop(widget, probe, app_probe, action, select, undo):
    """Attempting to invoke edit actions with a readonly TextInput should
    not change anything"""
    if not app_probe.edit_menu_noop_enabled:
        pytest.xfail("Platform does not have Edit menu that enables but no-ops")
    widget.focus()
    await probe.redraw("Widget focused")
    widget.value = "About to be readonly"
    await probe.redraw("Initial text is setup with focus")
    await probe.type_character("x")
    await probe.redraw("Typed x")
    await probe.type_character("y")
    await probe.redraw("Typed y")
    if undo:
        await probe.undo()  # Undo once so Redo has potential to do things
    initial_text = widget.value

    widget.readonly = True
    if select:
        probe.select_range(len(probe.value) - 2, 2)
        await probe.redraw("Range selected")
    app_probe.perform_edit_action(action)
    await probe.redraw("Edit action performed; should be no-op")
    assert widget.value == initial_text

    widget.readonly = False
    await probe.redraw("Widget is no longer readonly")
    app_probe.perform_edit_action(action)
    await probe.redraw("Widget is no longer readonly")

    # Non-readonly performs an action.
    assert widget.value != initial_text


async def test_suppressed_native_change(widget, probe, on_change):
    """Native text configuration must not emit user-visible change events."""
    impl = widget._impl
    if not hasattr(impl, "_suppress_on_change"):
        pytest.skip("Backend does not suppress native configuration callbacks")

    impl._suppress_on_change = True
    try:
        if hasattr(impl, "_on_change"):
            # Android routes TextWatcher notifications through _on_change.
            impl._on_change()
        elif hasattr(impl, "native_text"):
            # Cocoa MultilineTextInput uses a custom NSTextView delegate.
            impl.native_text.textDidChange_(None)
        else:
            # Cocoa TextInput receives notifications through its NSTextField delegate.
            impl.native.textDidChange_(None)
    finally:
        impl._suppress_on_change = False

    on_change.assert_not_called()
