from abc import abstractmethod

from rubicon.objc import SEL, objc_method, objc_property

from toga.constants import DECORATIVE
from toga_iOS.app import App
from toga_iOS.colors import native_color
from toga_iOS.constraints import Constraints
from toga_iOS.libs import UITapGestureRecognizer


class Widget:
    def __init__(self, interface):
        super().__init__()
        self.interface = interface
        self._container = None
        self.constraints = None
        self.native = None
        # How many times the user's preferred text size had changed when the widget's
        # font was last applied.
        self._text_size_changes = App._text_size_changes
        self.create()

        # Many widgets have a "transparent" background; however, some widgets use
        # UIColor.ClearColor, and some use UIExtendedGrayColorSpace 0 0, which has
        # slightly different color mixing characteristics. Widgets like TextInput use
        # `None` as their initial background color, so that always adapts to light/dark
        # mode. Preserve the initial background color on the freshly created widget so
        # that we can reset back to that color when background_color is set to None. See
        # #3104 for details.
        self._default_background_color = self.native.backgroundColor

    @abstractmethod
    def create(self): ...

    def set_app(self, app):
        pass

    def set_window(self, window):
        # A change to the user's preferred text size only reaches widgets that are in a
        # window, so catch up with any change made while this widget was out of one.
        if window is not None:
            self.update_text_size()

    def update_text_size(self):
        """Reapply the font if the user's preferred text size has changed since it was
        last applied."""
        if self._text_size_changes != App._text_size_changes:
            self._text_size_changes = App._text_size_changes
            # Font sizes are scaled to the text size when they're loaded, so reapply the
            # font; this also refreshes the layout.
            self.interface.style.apply("font_size")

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
        return self.native.isEnabled()

    def set_enabled(self, value):
        self.native.setEnabled(value)

    def set_alt_label(self, value):
        self.native.accessibilityElementsHidden = value is DECORATIVE
        self.native.accessibilityLabel = None if value is DECORATIVE else value

    @property
    def has_focus(self):
        return self.native.isFirstResponder

    def focus(self):
        if not self.has_focus:
            self.native.becomeFirstResponder()

    def get_tab_index(self):
        self.interface.factory.not_implemented("Widget.get_tab_index()")

    def set_tab_index(self, tab_index):
        self.interface.factory.not_implemented("Widget.set_tab_index()")

    # APPLICATOR

    def set_bounds(self, x, y, width, height):
        # print("SET BOUNDS", self, x, y, width, height, self.container.top_offset)
        self.constraints.update(x, y, width, height)

    def set_text_align(self, alignment):
        pass

    def set_hidden(self, hidden):
        self.native.setHidden(hidden)

    def set_font(self, font):
        # By default, font can't be changed
        pass

    def set_color(self, color):
        # By default, color can't be changed
        pass

    def set_background_color(self, color):
        self.native.backgroundColor = (
            self._default_background_color if color is None else native_color(color)
        )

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


class TogaDismissRecognizer(UITapGestureRecognizer):
    responder = objc_property(object, weak=True)

    @objc_method
    def onTap_(self, recognizer) -> None:  # pragma: no cover
        # To keep consistency with non-mobile platforms, resign first responder
        # status (dismissing the keyboard or picker) when the user taps outside
        # the responder. This can't be emulated in CI because it requires an
        # actual touch event; however, it's entirely cosmetic, so we can live
        # with the missing coverage.
        point = recognizer.locationInView(self.responder)
        if not self.responder.pointInside(point, withEvent=None):
            self.responder.resignFirstResponder()


class DismissableWidget(Widget):
    _dismiss_recognizer = None

    def _start_dismiss_on_tap_outside(self):
        # Called when editing begins. The recognizer is only attached to the
        # window while editing, so it can't interfere with touches the rest of
        # the time. A tap recognizer won't fire for scrolls or drags, and doesn't
        # cancel the tap's delivery to whatever view was actually tapped.
        self._dismiss_recognizer = TogaDismissRecognizer.alloc().init()
        self._dismiss_recognizer.responder = self.native
        self._dismiss_recognizer.addTarget(
            self._dismiss_recognizer, action=SEL("onTap:")
        )
        self._dismiss_recognizer.cancelsTouchesInView = False
        self.interface.window._impl.native.addGestureRecognizer(
            self._dismiss_recognizer
        )

    def _stop_dismiss_on_tap_outside(self):
        # Called when editing ends.
        assert self._dismiss_recognizer is not None, "Editing ended without beginning"
        self._dismiss_recognizer.view.removeGestureRecognizer(self._dismiss_recognizer)
        self._dismiss_recognizer = None
