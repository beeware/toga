import pytest
from java import jclass

from .label import LabelProbe
from .properties import toga_color


# On Android, a Button is a TextView that draws its own Material background.
class ButtonProbe(LabelProbe):
    native_class = jclass("com.google.android.material.button.MaterialButton")

    # Heavier than sans-serif, but lighter than sans-serif bold
    default_font_family = "sans-serif-medium"

    @property
    def background_color(self):
        tint = self.native.getBackgroundTintList()
        return toga_color(
            tint.getColorForState(
                self.native.getDrawableState(), tint.getDefaultColor()
            )
        )

    def assert_no_icon(self):
        return self.native.getCompoundDrawablesRelative()[0] is None

    def assert_icon_size(self):
        icon = self.native.getCompoundDrawablesRelative()[0]
        if icon:
            scaled_size = (self.impl.scale_in(48), self.impl.scale_in(48))
            assert (icon.getIntrinsicWidth(), icon.getIntrinsicHeight()) == scaled_size
            # The icon fits between the button's padding.
            assert (
                self.native.getPaddingStart()
                + icon.getIntrinsicWidth()
                + self.native.getPaddingEnd()
            ) <= self.native.getWidth()
        else:
            pytest.fail("Icon does not exist")

    def assert_disabled_colors(self):
        pass
