from toga.constants import Autofill
from toga_web.libs import create_proxy

from .base import Widget

AUTOCOMPLETE = {
    Autofill.USERNAME: "username",
    Autofill.EMAIL: "email",
    Autofill.CURRENT_PASSWORD: "current-password",
    Autofill.NEW_PASSWORD: "new-password",
}


class TextInput(Widget):
    def create(self):
        self._return_listener = None
        self.native = self._create_native_widget("wa-input")
        self.native.addEventListener("input", create_proxy(self.dom_input))
        self.native.addEventListener("change", create_proxy(self.dom_change))
        self.native.addEventListener("focus", create_proxy(self.dom_focus))
        self.native.addEventListener("blur", create_proxy(self.dom_blur))

    def dom_input(self, event):
        self.interface._value_changed()

    def dom_change(self, event):
        self.interface.on_confirm()

    def dom_focus(self, event):
        self.interface.on_gain_focus()

    def dom_blur(self, event):
        self.interface.on_lose_focus()

    def set_readonly(self, value):
        self.native.readOnly = value

    def get_placeholder(self):
        return self.native.placeholder

    def set_placeholder(self, value):
        self.native.placeholder = value

    def set_autofill(self, value):
        if value is None:
            self.native.removeAttribute("autocomplete")
        else:
            self.native.setAttribute("autocomplete", AUTOCOMPLETE[value])

    def get_value(self):
        return self.native.value

    def set_value(self, value):
        self.native.value = value
        self.interface._value_changed()

    def set_font(self, font):
        pass

    def set_text_align(self, value):
        pass

    def rehint(self):
        pass

    def set_on_change(self, handler):
        pass

    def set_error(self, error_message):
        pass

    def clear_error(self):
        pass

    def is_valid(self):
        self.interface.factory.not_implemented("TextInput.is_valid()")
        return True
