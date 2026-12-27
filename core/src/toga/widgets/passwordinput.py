from __future__ import annotations

from typing import Any

from .textinput import TextInput


class PasswordInput(TextInput):
    """Create a new password input widget."""

    def _create(self) -> Any:
        return self.factory.PasswordInput(interface=self)

    @property
    def autocorrect(self) -> bool:
        """A password is never corrected, so this is always `False`."""
        return False

    @autocorrect.setter
    def autocorrect(self, value: object) -> None:
        self._impl.set_autocorrect(False)

    @property
    def autocapitalize(self) -> bool:
        """A password is never capitalized, so this is always `False`."""
        return False

    @autocapitalize.setter
    def autocapitalize(self, value: object) -> None:
        self._impl.set_autocapitalize(False)
