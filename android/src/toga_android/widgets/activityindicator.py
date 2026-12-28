from android.view import View

from .base import Widget

try:
    from com.google.android.material.progressindicator import (
        CircularProgressIndicator,
    )
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    CircularProgressIndicator = None


class ActivityIndicator(Widget):
    def create(self):
        self.require_material(CircularProgressIndicator, "CircularProgressIndicator")

        self.native = CircularProgressIndicator(self._native_activity)
        # Always set as running and we just control visibility.
        self.native.setIndeterminate(True)
        self._running = False
        self._hidden = False

    def is_running(self):
        return self._running

    def start(self):
        self._running = True
        self.native.setVisibility(View.INVISIBLE if self._hidden else View.VISIBLE)

    def stop(self):
        self._running = False
        self.native.setVisibility(View.INVISIBLE)

    def set_hidden(self, hidden):
        if hidden or not self._running:
            self.native.setVisibility(View.INVISIBLE)
        else:
            self.native.setVisibility(View.VISIBLE)
        self._hidden = hidden

    def rehint(self):
        self.native.measure(
            View.MeasureSpec.UNSPECIFIED,
            View.MeasureSpec.UNSPECIFIED,
        )
        # The native widget always draws at its measured size, whatever size the
        # layout gives it, so don't round, or the layout would leave a gap next to it.
        self.interface.intrinsic.width = self.scale_out(
            self.native.getMeasuredWidth(), rounding=None
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native.getMeasuredHeight(), rounding=None
        )
