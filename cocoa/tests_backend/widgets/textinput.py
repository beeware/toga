from rubicon.objc import ObjCClass

from toga.colors import TRANSPARENT
from toga.constants import RIGHT
from toga_cocoa.libs import (
    NSColor,
    NSLeftTextAlignment,
    NSRange,
    NSRightTextAlignment,
    NSTextField,
    NSTextView,
)

from .base import SimpleProbe
from .properties import toga_color, toga_text_align

NSSpellChecker = ObjCClass("NSSpellChecker")


class TextInputProbe(SimpleProbe):
    native_class = NSTextField
    redo_available = True

    @property
    def value(self):
        return str(
            self.native.placeholderString
            if self.placeholder_visible
            else self.native.stringValue
        )

    @property
    def value_hidden(self):
        return False

    @property
    def placeholder_visible(self):
        # macOS manages it's own placeholder visibility.
        # We can use the existence of widget text as a proxy.
        return not bool(self.native.stringValue)

    @property
    def placeholder_hides_on_focus(self):
        return False

    @property
    def color(self):
        return toga_color(self.native.textColor)

    @property
    def background_color(self):
        if self.native.drawsBackground:
            # Confirm the widget is bezeled
            assert self.native.isBezeled()
            # A backgroundColor of None is unsafe, and may not produce
            # the correct background.
            assert self.native.backgroundColor is not None
            if self.native.backgroundColor != NSColor.textBackgroundColor:
                return toga_color(self.native.backgroundColor)
            else:
                return None
        else:
            # Confirm the widget is not bezeled
            assert not self.native.isBezeled()
            return TRANSPARENT

    @property
    def font(self):
        return self.native.font

    @property
    def text_align(self):
        result = toga_text_align(self.native.alignment)
        if result == RIGHT:
            assert self.impl.error_label.alignment == NSLeftTextAlignment
        else:
            assert self.impl.error_label.alignment == NSRightTextAlignment
        return result

    def assert_vertical_text_align(self, expected):
        # Vertical alignment isn't configurable on NSTextField
        pass

    @property
    def readonly(self):
        return not self.native.isEditable()

    @property
    def has_focus(self):
        # When the NSTextField gets focus, a field editor is created, and that editor
        # has the original widget as the delegate. The first responder is
        # the Field Editor.
        return isinstance(self.native.window.firstResponder, NSTextView) and (
            self.native.window.firstResponder.delegate == self.native
        )

    @property
    def supports_smart_text_substitution(self):
        return True

    @property
    def supports_spelling_error_detection(self):
        return True

    @property
    def has_spelling_error(self):
        editor = self.native.currentEditor()
        if editor is None or not editor.isContinuousSpellCheckingEnabled():
            return False
        result = NSSpellChecker.sharedSpellChecker.checkSpellingOfString_startingAt_(
            self.value, 0
        )
        return result.location < len(self.value)

    def assert_spell_checking(self, value):
        assert (
            bool(self.native.currentEditor().isContinuousSpellCheckingEnabled())
            is value
        )

    def assert_smart_text(self, value):
        editor = self.native.currentEditor()
        assert bool(editor.isAutomaticQuoteSubstitutionEnabled()) is value
        assert bool(editor.isAutomaticDashSubstitutionEnabled()) is value

    def set_cursor_at_end(self):
        self.native.currentEditor().selectedRange = NSRange(len(self.value), 0)
