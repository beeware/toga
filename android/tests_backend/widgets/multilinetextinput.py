import pytest

from .textinput import TextInputProbe


class MultilineTextInputProbe(TextInputProbe):
    supports_simulate_mouse_wheel = False

    @property
    def document_height(self):
        return (
            self.native.getCompoundPaddingTop()
            + self.native.getLayout().getHeight()
            + self.native.getCompoundPaddingBottom()
        ) / self.scale_factor

    @property
    def document_width(self):
        # Round this in the same way as the width property, so they can be compared.
        return round(
            (
                self.native.getCompoundPaddingLeft()
                + self.native.getLayout().getWidth()
                + self.native.getCompoundPaddingRight()
            )
            / self.scale_factor
        )

    @property
    def vertical_scroll_position(self):
        return self.native.getScrollY() / self.scale_factor

    async def wait_for_scroll_completion(self):
        pass

    def paste_rich_text(self, text):
        pytest.skip("Pasting rich text not supported on this platform")

    @property
    def typing_font(self):
        pytest.skip("Pasting rich text not supported on this platform")
