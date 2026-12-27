from android.graphics import RectF
from androidx.camera.view import PreviewView

from .base import SimpleProbe


class CameraPreviewProbe(SimpleProbe):
    native_class = PreviewView

    @property
    def target_frame(self):
        if self.native.getForeground() is None:
            return None
        # The outline is drawn in CSS pixels.
        bounds = RectF()
        self.impl.outline_path.computeBounds(bounds, True)
        return (bounds.left, bounds.top, bounds.width(), bounds.height())
