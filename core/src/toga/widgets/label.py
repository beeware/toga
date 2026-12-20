from __future__ import annotations

from typing import Any

from toga.constants import DECORATIVE

from .base import StyleT, Widget


class Label(Widget):
    _supports_overflow = True

    def __init__(
        self,
        text: str,
        id: str | None = None,
        style: StyleT | None = None,
        alt_label: str | DECORATIVE | None = None,
        **kwargs,
    ):
        """Create a new text label.

        :param text: Text of the label.
        :param id: The ID for the widget.
        :param style: A style object. If no style is provided, a default style
            will be applied to the widget.
        :param alt_label: The text that screen readers use to describe the widget.
            See [`alt_label`][toga.Widget.alt_label].
        :param kwargs: Initial [Pack](/reference/api/style/pack.md) style properties.
            These override matching properties on the `style` argument.
        """
        super().__init__(id, style, alt_label=alt_label, **kwargs)

        self.text = text

    def _create(self) -> Any:
        return self.factory.Label(interface=self)

    def focus(self) -> None:
        """No-op; Label cannot accept input focus."""

    @property
    def text(self) -> str:
        """The text displayed by the label.

        `None`, and the Unicode codepoint U+200B (ZERO WIDTH SPACE), will be
        interpreted and returned as an empty string. Any other object will be
        converted to a string using `str()`.
        """
        return self._impl.get_text()

    @text.setter
    def text(self, value: object) -> None:
        if value is None or value == "\u200b":
            text = ""
        else:
            text = str(value)

        self._impl.set_text(text)
        self.refresh()
