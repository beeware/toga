from rubicon.objc import objc_method, objc_property
from travertino.size import at_least

from toga.colors import TRANSPARENT
from toga_cocoa.colors import native_color
from toga_cocoa.libs import (
    NSBezelBorder,
    NSColor,
    NSScrollView,
    NSTextAlignment,
    NSTextView,
    NSViewHeightSizable,
    NSViewWidthSizable,
)

from .base import Widget


class TogaTextView(NSTextView):
    interface = objc_property(object, weak=True)
    impl = objc_property(object, weak=True)

    @objc_method
    def textDidBeginEditing_(self, notification) -> None:
        self.impl.set_smart_text(self.impl.interface.smart_text)
        self.impl.set_spell_checking(self.impl.interface.spell_checking)

    @objc_method
    def textDidChange_(self, notification) -> None:
        # The view is assigned its interface before it is installed as its delegate.
        if not self.impl._suppress_on_change:
            self.interface.on_change()


class MultilineTextInput(Widget):
    def create(self):
        # Create a multiline view, and put it in a scroll view.
        # The scroll view is the native, because it's the outer container.
        self.native = NSScrollView.alloc().init()
        self.native.hasVerticalScroller = True
        self.native.hasHorizontalScroller = False
        self.native.autohidesScrollers = False
        self.native.borderType = NSBezelBorder

        # Create the actual text widget. Native configuration can generate
        # delegate notifications, so suppress them until initialization is complete.
        self._suppress_on_change = True
        self.native_text = TogaTextView.alloc().init()
        self.native_text.interface = self.interface
        self.native_text.impl = self
        self.native_text.delegate = self.native_text

        self.native_text.editable = True
        self.native_text.selectable = True
        self.native_text.allowsUndo = True
        self.native_text.richText = False
        self.native_text.verticallyResizable = True
        self.native_text.horizontallyResizable = False
        self.native_text.usesAdaptiveColorMappingForDarkAppearance = True
        self.native_text.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable

        # Put the text view in the scroll window.
        self.native.documentView = self.native_text

        # Add the layout constraints
        self.add_constraints()
        self._suppress_on_change = False

    def set_spell_checking(self, value):
        self._suppress_on_change = True
        try:
            self.native_text.setContinuousSpellCheckingEnabled(value)
        finally:
            self._suppress_on_change = False

    def set_smart_text(self, value):
        # Changing these native options can emit textDidChange notifications.
        self._suppress_on_change = True
        try:
            self.native_text.setAutomaticQuoteSubstitutionEnabled(value)
            self.native_text.setAutomaticDashSubstitutionEnabled(value)
        finally:
            self._suppress_on_change = False

    def get_placeholder(self):
        return str(self.native_text.placeholderString)

    def set_placeholder(self, value):
        self.native_text.placeholderString = value

    def get_enabled(self):
        return self.native_text.isSelectable()

    def set_enabled(self, value):
        self.native_text.editable = value
        self.native_text.selectable = value

    def set_alt_label(self, value):
        self._set_alt_label(self.native_text, value)

    def get_readonly(self):
        return not self.native_text.isEditable()

    def set_readonly(self, value):
        self.native_text.editable = not value

    def get_value(self):
        return str(self.native_text.string)

    def set_value(self, value):
        self.native_text.string = value
        self.interface.on_change()

    def set_color(self, value):
        self.native_text.textColor = native_color(value)

    def set_background_color(self, color):
        if color == TRANSPARENT:
            # Both the text view and the scroll view need to be made transparent
            self.native.drawsBackground = False
            # Be explicit about setting background color to
            # clear here, else a macOS bug will show a spurious
            # red margin at the right of the scroll view.
            self.native_text.backgroundColor = NSColor.clearColor
            self.native_text.drawsBackground = False
        else:
            # Both the text view and the scroll view need to be opaque,
            # but only the text view needs a color.
            self.native.drawsBackground = True
            self.native_text.drawsBackground = True
            if color is None:
                self.native_text.backgroundColor = NSColor.textBackgroundColor
            else:
                self.native_text.backgroundColor = native_color(color)

    def set_text_align(self, value):
        self.native_text.alignment = NSTextAlignment(value)

    def set_font(self, font):
        self.native_text.font = font._impl.native

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)

    def scroll_to_bottom(self):
        self.native_text.scrollToEndOfDocument(None)

    def scroll_to_top(self):
        self.native_text.scrollToBeginningOfDocument(None)
