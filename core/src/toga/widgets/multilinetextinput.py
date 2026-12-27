from __future__ import annotations

from typing import Any, Protocol

import toga
from toga.constants import DECORATIVE
from toga.handlers import wrapped_handler

from .base import StyleT, Widget


class OnChangeHandler(Protocol):
    def __call__(self, widget: MultilineTextInput, **kwargs: Any) -> None:
        """A handler to invoke when the value is changed.

        :param widget: The MultilineTextInput that was changed.
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


class MultilineTextInput(Widget):
    def __init__(
        self,
        id: str | None = None,
        style: StyleT | None = None,
        value: str | None = None,
        readonly: bool = False,
        placeholder: str | None = None,
        on_change: toga.widgets.multilinetextinput.OnChangeHandler | None = None,
        autocorrect: bool = True,
        autocapitalize: bool = True,
        alt_label: str | DECORATIVE | None = None,
        **kwargs,
    ):
        """Create a new multi-line text input widget.

        :param id: The ID for the widget.
        :param style: A style object. If no style is provided, a default style
            will be applied to the widget.
        :param value: The initial content to display in the widget.
        :param readonly: Can the value of the widget be modified by the user?
        :param placeholder: The content to display as a placeholder when
            there is no user content to display.
        :param on_change: A handler that will be invoked when the value of
            the widget changes.
        :param autocorrect: Should the platform correct spelling as the user types?
        :param autocapitalize: Should the platform capitalize the first letter of
            each sentence?
        :param alt_label: The text that screen readers use to describe the widget.
            See [`alt_label`][toga.Widget.alt_label].
        :param kwargs: Initial [Pack](/reference/api/style/pack.md) style properties.
            These override matching properties on the `style` argument.
        """
        super().__init__(id, style, alt_label=alt_label, **kwargs)

        # Set a dummy handler before installing the actual on_change, because we do not
        # want on_change triggered by the initial value being set
        self.on_change = None
        self.value = value

        # Set all the properties
        self.readonly = readonly
        self.autocorrect = autocorrect
        self.autocapitalize = autocapitalize
        self.placeholder = placeholder
        self.on_change = on_change

    def _create(self) -> Any:
        return self.factory.MultilineTextInput(interface=self)

    @property
    def placeholder(self) -> str:
        """The placeholder text for the widget.

        A value of `None` will be interpreted and returned as an empty string.
        Any other object will be converted to a string using `str()`.
        """
        return self._impl.get_placeholder()

    @placeholder.setter
    def placeholder(self, value: object) -> None:
        self._impl.set_placeholder("" if value is None else str(value))
        self.refresh()

    @property
    def readonly(self) -> bool:
        """Can the value of the widget be modified by the user?

        This only controls manual changes by the user (i.e., typing at the
        keyboard). Programmatic changes are permitted while the widget has
        `readonly` enabled.
        """
        return self._impl.get_readonly()

    @readonly.setter
    def readonly(self, value: object) -> None:
        self._impl.set_readonly(bool(value))

    @property
    def autocorrect(self) -> bool:
        """Should the platform correct spelling as the user types?

        Turn this off for input that isn't made of dictionary words, such as names,
        codes or acronyms. This only has an effect on iOS and Android.
        """
        return self._autocorrect

    @autocorrect.setter
    def autocorrect(self, value: object) -> None:
        self._autocorrect = bool(value)
        self._impl.set_autocorrect(self._autocorrect)

    @property
    def autocapitalize(self) -> bool:
        """Should the platform capitalize the first letter of each sentence?

        This only has an effect on iOS and Android.
        """
        return self._autocapitalize

    @autocapitalize.setter
    def autocapitalize(self, value: object) -> None:
        self._autocapitalize = bool(value)
        self._impl.set_autocapitalize(self._autocapitalize)

    @property
    def value(self) -> str:
        """The text to display in the widget.

        A value of `None` will be interpreted and returned as an empty string.
        Any other object will be converted to a string using `str()`.
        """
        return self._impl.get_value()

    @value.setter
    def value(self, value: object) -> None:
        self._impl.set_value("" if value is None else str(value))
        self.refresh()

    def scroll_to_bottom(self) -> None:
        """Scroll the view to make the bottom of the text field visible."""
        self._impl.scroll_to_bottom()

    def scroll_to_top(self) -> None:
        """Scroll the view to make the top of the text field visible."""
        self._impl.scroll_to_top()

    @property
    def on_change(self) -> OnChangeHandler:
        """The handler to invoke when the value of the widget changes."""
        return self._on_change

    @on_change.setter
    def on_change(
        self, handler: toga.widgets.multilinetextinput.OnChangeHandler
    ) -> None:
        self._on_change = wrapped_handler(self, handler)
