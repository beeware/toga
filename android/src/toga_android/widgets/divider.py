from android.widget import LinearLayout
from travertino.size import at_least

from .base import Widget

try:
    from com.google.android.material.divider import MaterialDivider
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialDivider = None


class Divider(Widget):
    def create(self):
        if MaterialDivider is None:  # pragma: no cover
            raise RuntimeError(
                "Unable to import MaterialDivider. Ensure that the Material "
                "system package (com.google.android.material:material:1.12.0) "
                "is listed in your app's dependencies."
            )

        # MaterialDivider draws a line that fills the whole view, so a view that's
        # narrow and tall gives a vertical divider.
        self.native = MaterialDivider(self._native_activity)

        self._direction = self.interface.HORIZONTAL

    def set_background_color(self, value):
        # Do nothing, since background color of Divider shouldn't be changed.
        pass

    def get_direction(self):
        return self._direction

    def set_direction(self, value):
        self._direction = value

        if value == self.interface.VERTICAL:
            # Set the height for a vertical divider
            params = LinearLayout.LayoutParams(1, self.interface._MIN_HEIGHT)
        else:
            # Set the width for a horizontal divider
            params = LinearLayout.LayoutParams(self.interface._MIN_WIDTH, 1)

        self.native.setLayoutParams(params)

    def rehint(self):
        if self.get_direction() == self.interface.VERTICAL:
            self.interface.intrinsic.width = 1
            self.interface.intrinsic.height = at_least(self.native.getHeight())
        else:
            self.interface.intrinsic.width = at_least(self.native.getWidth())
            self.interface.intrinsic.height = 1
