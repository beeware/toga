from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

import toga

from .base import StyleT
from .textinput import TextInput


class PasswordInput(TextInput):
    """Create a new password input widget."""

    def __init__(
        self,
        id: str | None = None,
        style: StyleT | None = None,
        value: str | None = None,
        readonly: bool = False,
        placeholder: str | None = None,
        on_change: toga.widgets.textinput.OnChangeHandler | None = None,
        on_confirm: toga.widgets.textinput.OnConfirmHandler | None = None,
        on_gain_focus: toga.widgets.textinput.OnGainFocusHandler | None = None,
        on_lose_focus: toga.widgets.textinput.OnLoseFocusHandler | None = None,
        validators: Iterable[Callable[[str], str | None]] | None = None,
        **kwargs,
    ):
        if "spell_checking" in kwargs or "smart_text" in kwargs:
            raise TypeError(
                "PasswordInput does not accept smart_text or spell_checking arguments"
            )
        super().__init__(
            id=id,
            style=style,
            value=value,
            readonly=readonly,
            placeholder=placeholder,
            on_change=on_change,
            on_confirm=on_confirm,
            on_gain_focus=on_gain_focus,
            on_lose_focus=on_lose_focus,
            validators=validators,
            smart_text=False,
            spell_checking=False,
            **kwargs,
        )

    @property
    def spell_checking(self) -> bool:
        """Always `False`; spell checking is disabled for passwords."""
        return False

    @spell_checking.setter
    def spell_checking(self, value: object) -> None:
        self._impl.set_spell_checking(False)

    @property
    def smart_text(self) -> bool:
        """Always `False`; smart text substitutions are disabled for passwords."""
        return False

    @smart_text.setter
    def smart_text(self, value: object) -> None:
        self._impl.set_smart_text(False)

    def _create(self) -> Any:
        return self.factory.PasswordInput(interface=self)
