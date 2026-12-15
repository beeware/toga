import pytest

from toga.constants import DECORATIVE
from toga_iOS.libs import UIStackView

from .base import SimpleProbe, UIControlEventValueChanged
from .properties import toga_color


class SwitchProbe(SimpleProbe):
    native_class = UIStackView

    def __init__(self, widget):
        super().__init__(widget)
        self.native_label = widget._impl.native_label
        self.native_switch = widget._impl.native_switch

    @property
    def enabled(self):
        return self.native_label.isEnabled() and self.native_switch.isEnabled()

    @property
    def alt_label(self):
        if self.native.accessibilityElementsHidden:
            return DECORATIVE
        label = self.native_switch.accessibilityLabel
        return None if label is None else str(label)

    @property
    def text(self):
        return str(self.native_label.text)

    @property
    def color(self):
        return toga_color(self.native_label.textColor)

    @property
    def background_color(self):
        pytest.skip("Background color not yet implemented for Switch on iOS")

    @property
    def font(self):
        return self.native_label.font

    def assert_width(self, min_width, max_width):
        super().assert_width(min_width, max_width)

        # Also check the width of the two inner components
        label_width = self.native_label.bounds.size.width
        switch_width = self.native_switch.bounds.size.width

        # The switch should be ~51px wide until <= iOS 18, <64px wide > iOS 18
        MAX_SWITCH_WIDTH = 65

        assert (
            (min_width - MAX_SWITCH_WIDTH)
            <= label_width
            <= (max_width - MAX_SWITCH_WIDTH)
        ), (
            f"Label width ({label_width}) not in range "
            f"({min_width - MAX_SWITCH_WIDTH}, {max_width - MAX_SWITCH_WIDTH})"
        )
        assert 0 <= switch_width <= MAX_SWITCH_WIDTH, (
            f"Switch width ({switch_width}) not in range (0-60)"
        )

    def assert_height(self, min_height, max_height):
        super().assert_height(min_height, max_height)

        label_height = self.native_label.bounds.size.height
        switch_height = self.native_switch.bounds.size.height

        # label and switch height isn't affected by widget sizing
        assert 20 <= label_height <= 30, (
            f"Label height ({label_height}) not in range (20, 30)"
        )
        assert 25 <= switch_height <= 40, (
            f"Switch height ({switch_height}) not in range (25, 40)"
        )

    async def press(self):
        self.native_switch.sendActionsForControlEvents(UIControlEventValueChanged)
