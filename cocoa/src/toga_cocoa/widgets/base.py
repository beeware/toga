from abc import ABC, abstractmethod
from contextlib import contextmanager

from toga.colors import TRANSPARENT
from toga.constants import DECORATIVE
from toga_cocoa.colors import native_color
from toga_cocoa.constraints import Constraints


class Widget(ABC):
    def __init__(self, interface):
        super().__init__()
        self.interface = interface
        self._container = None
        self.constraints = None
        self.native = None
        self._default_accessibility_element = None
        self.create()

    @abstractmethod
    def create(self): ...

    def set_app(self, app):  # noqa B027
        pass

    def set_window(self, window):  # noqa B027
        pass

    @property
    def container(self):
        return self._container

    @container.setter
    def container(self, container):
        if self.container:
            assert container is None, f"{self} already has a container"

            # Existing container should be removed
            self.constraints.container = None
            self._container = None
            self.native.removeFromSuperview()
        elif container:
            # setting container
            self._container = container
            self._container.native.addSubview(self.native)
            self.constraints.container = container

        for child in self.interface.children:
            child._impl.container = container

        self.rehint()

    def get_enabled(self):
        return self.native.isEnabled

    def set_enabled(self, value):
        self.native.enabled = value

    def set_alt_label(self, value):
        self._set_alt_label(self.native, value)

    def _set_alt_label(self, native, value):
        # A control that's backed by a cell presents the cell to assistive
        # technology, rather than the control itself.
        target = getattr(native, "cell", None) or native
        # Once it has been set, isAccessibilityElement() reports the new value, so
        # remember the platform's original value before the first change. Setting
        # alt_label back to None restores it; it varies between controls and views.
        if self._default_accessibility_element is None:
            self._default_accessibility_element = target.isAccessibilityElement()
        # A plain view, such as a canvas, has to be made an accessibility element
        # before its label is read.
        target.setAccessibilityElement(
            self._default_accessibility_element
            if value is None
            else value is not DECORATIVE
        )
        target.setAccessibilityLabel(None if value is DECORATIVE else value)

    # APPLICATOR

    def set_bounds(self, x, y, width, height):
        # print(f"SET BOUNDS ON {self.interface} {width}x{height} @ ({x},{y})")
        self.constraints.update(x, y, width, height)

    def set_text_align(self, alignment):  # noqa B027
        pass

    def set_hidden(self, hidden):
        self.native.setHidden(hidden)

    def set_font(self, font):  # noqa B027
        pass

    def set_color(self, color):  # noqa B027
        pass

    def set_background_color(self, color):
        if color is TRANSPARENT:
            self.native.drawsBackground = False
        else:
            self.native.backgroundColor = native_color(color)
            self.native.drawsBackground = True

    @property
    def has_focus(self):
        return (
            self.native.window is not None
            and self.native.window.firstResponder == self.native
        )

    def focus(self):
        if not self.has_focus and self.interface.window:
            self.interface.window._impl.native.makeFirstResponder(self.native)

    @contextmanager
    def focus_safe(self):
        if self.has_focus:
            # Some operations in Cocoa like changing text alignment does not work
            # if we have focus. Drop focus, then restore once the operation is done.
            self.interface.window._impl.native.makeFirstResponder(None)
            restore_focus = True
        else:
            restore_focus = False

        yield

        if restore_focus:
            self.focus()

    def get_tab_index(self):
        self.interface.factory.not_implemented("Widget.get_tab_index()")

    def set_tab_index(self, tab_index):
        self.interface.factory.not_implemented("Widget.set_tab_index()")

    # INTERFACE

    def add_child(self, child):
        child.container = self.container

    def insert_child(self, index, child):
        self.add_child(child)

    def remove_child(self, child):
        child.container = None

    def add_constraints(self):
        self.constraints = Constraints(self)

    def refresh(self):
        self.rehint()

    @abstractmethod
    def rehint(self): ...
