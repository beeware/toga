from java import jclass

from .base import SimpleProbe


class ProgressBarProbe(SimpleProbe):
    native_class = jclass(
        "com.google.android.material.progressindicator.LinearProgressIndicator"
    )

    @property
    def is_determinate(self):
        return self.native.getMax() != 0

    @property
    def is_animating_indeterminate(self):
        # The Android "isIndeterminate" attribute encompasses animation status
        return self.native.isIndeterminate()

    @property
    def position(self):
        return self.native.getProgress() / self.native.getMax()

    @property
    def height(self):
        # The native progress bar always has the same height, and is centered
        # vertically in its container, so report the height the layout gives the
        # widget.
        return round(self.native_toplevel.getHeight() / self.scale_factor)

    async def wait_for_animation(self):
        # LinearProgressIndicator has internal animation handling;
        # no special handling required.
        pass
