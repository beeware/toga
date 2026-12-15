from js import CustomEvent

from toga_web.libs import create_element, create_proxy

from .base import Widget


class Selection(Widget):
    def create(self):
        self.native = self._create_native_widget("wa-select")
        self.native.addEventListener("change", create_proxy(self.dom_change))

    def dom_change(self, event):
        self.interface.on_change()

    def source_clear(self):
        while self.native.firstElementChild:
            self.native.removeChild(self.native.firstElementChild)

    def source_insert(self, *, index, item):
        display_text = self.interface._title_for_item(item)
        # Set the value now, not later: wa-select drops a value that no option has.
        option = create_element("wa-option", value=str(index))
        option.textContent = display_text
        try:
            native_value = self.native.value
        except AttributeError:
            native_value = ""
        if index >= len(self.native.children):
            self.native.appendChild(option)
        else:
            self.native.insertBefore(option, self.native.children[index])
        if not native_value:
            self.native.value = str(index)

    def get_selected_index(self):
        try:
            value = self.native.value
        except AttributeError:
            value = ""
        if value:
            return int(value)
        return None

    def select_item(self, index, item):
        self.native.value = str(index)
        self.native.dispatchEvent(CustomEvent.new("change"))

    def rehint(self):
        pass
