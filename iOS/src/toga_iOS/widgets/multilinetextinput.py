from ctypes import c_long

from rubicon.objc import NSRange, objc_method, objc_property, send_message
from travertino.size import at_least

from toga_iOS.colors import native_color
from toga_iOS.libs import (
    NSLayoutAttributeBottom,
    NSLayoutAttributeLeading,
    NSLayoutAttributeTop,
    NSLayoutAttributeTrailing,
    NSLayoutConstraint,
    NSLayoutRelationEqual,
    NSTextAlignment,
    UIKeyInput,
    UILabel,
    UITextSpellCheckingType,
    UITextView,
)
from toga_iOS.widgets.base import DismissableWidget


class TogaMultilineTextView(UITextView, protocols=[UIKeyInput]):
    interface = objc_property(object, weak=True)
    impl = objc_property(object, weak=True)

    @objc_method
    def textViewDidBeginEditing_(self, text_view):
        self.impl._start_dismiss_on_tap_outside()
        self.placeholder_label.setHidden(True)
        self.impl.set_smart_text(self.interface.smart_text)
        self.impl.set_spell_checking(self.interface.spell_checking)

    @objc_method
    def textViewDidEndEditing_(self, text_view):
        self.impl._stop_dismiss_on_tap_outside()
        self.placeholder_label.setHidden(len(text_view.text) > 0)

    @objc_method
    def textViewDidChange_(self, text_view):
        self.interface.on_change()


class MultilineTextInput(DismissableWidget):
    def create(self):
        self.native = TogaMultilineTextView.alloc().init()
        self.native.interface = self.interface
        self.native.impl = self
        self.native.delegate = self.native

        # Placeholder isn't natively supported, so we create our own
        self.placeholder_label = UILabel.alloc().init()
        self.placeholder_label.translatesAutoresizingMaskIntoConstraints = False
        self.placeholder_label.font = self.native.font
        self.placeholder_label.alpha = 0.5
        self.native.addSubview(self.placeholder_label)
        self.constrain_placeholder_label()

        # Delegate needs to update the placeholder depending on
        # input, so we give it just that to avoid a retain cycle
        self.native.placeholder_label = self.placeholder_label

        self.add_constraints()

    def constrain_placeholder_label(self):
        leading_constraint = NSLayoutConstraint.constraintWithItem(
            self.placeholder_label,
            attribute__1=NSLayoutAttributeLeading,
            relatedBy=NSLayoutRelationEqual,
            toItem=self.native,
            attribute__2=NSLayoutAttributeLeading,
            multiplier=1.0,
            constant=4.0,
        )
        trailing_constraint = NSLayoutConstraint.constraintWithItem(
            self.placeholder_label,
            attribute__1=NSLayoutAttributeTrailing,
            relatedBy=NSLayoutRelationEqual,
            toItem=self.native,
            attribute__2=NSLayoutAttributeTrailing,
            multiplier=1.0,
            constant=0,
        )
        top_constraint = NSLayoutConstraint.constraintWithItem(
            self.placeholder_label,
            attribute__1=NSLayoutAttributeTop,
            relatedBy=NSLayoutRelationEqual,
            toItem=self.native,
            attribute__2=NSLayoutAttributeTop,
            multiplier=1.0,
            constant=8.0,
        )
        bottom_constraint = NSLayoutConstraint.constraintWithItem(
            self.placeholder_label,
            attribute__1=NSLayoutAttributeBottom,
            relatedBy=NSLayoutRelationEqual,
            toItem=self.native,
            attribute__2=NSLayoutAttributeBottom,
            multiplier=1.0,
            constant=0,
        )
        self.native.addConstraints(
            [leading_constraint, trailing_constraint, top_constraint, bottom_constraint]
        )

    def set_smart_text(self, value):
        # UITextInputTraits: No = 1, Yes = 2.
        # These input-trait properties aren't exposed to Rubicon (see Rubicon#96).
        smart_text_type = 2 if value else 1
        send_message(
            self.native,
            "setSmartQuotesType:",
            smart_text_type,
            restype=None,
            argtypes=[c_long],
        )
        send_message(
            self.native,
            "setSmartDashesType:",
            smart_text_type,
            restype=None,
            argtypes=[c_long],
        )
        if self.native.isFirstResponder():
            self.native.reloadInputViews()

    def set_spell_checking(self, value):
        # UIKit input-trait properties are not exposed to Rubicon (see Rubicon#96).
        spelling = UITextSpellCheckingType.Yes if value else UITextSpellCheckingType.No
        send_message(
            self.native,
            "setSpellCheckingType:",
            spelling.value,
            restype=None,
            argtypes=[c_long],
        )

    def get_placeholder(self):
        return str(self.placeholder_label.text)

    def set_placeholder(self, value):
        self.placeholder_label.text = value

    def get_readonly(self):
        return not self.native.isEditable()

    def set_readonly(self, value):
        self.native.editable = not value

    def get_value(self):
        return str(self.native.text)

    def set_value(self, value):
        self.native.text = value
        self.placeholder_label.setHidden(self.has_focus or len(self.native.text) > 0)
        self.interface.on_change()

    def set_color(self, value):
        color = native_color(value)
        self.native.textColor = color
        self.placeholder_label.textColor = color

    def set_text_align(self, value):
        self.native.textAlignment = NSTextAlignment(value)

    def set_font(self, font):
        native_font = font._impl.native
        self.native.font = native_font
        self.placeholder_label.font = native_font

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)

    def scroll_to_bottom(self):
        self.native.scrollRangeToVisible(NSRange(len(self.native.text) - 1, 1))

    def scroll_to_top(self):
        self.native.scrollRangeToVisible(NSRange(0, 0))
