from toga_iOS.libs import UIBezierPath
from toga_iOS.widgets.camerapreview import TogaCameraPreview

from .base import SimpleProbe


class CameraPreviewProbe(SimpleProbe):
    native_class = TogaCameraPreview

    @property
    def target_frame(self):
        if self.impl.outline_layer.hidden:
            return None
        bounds = UIBezierPath.bezierPathWithCGPath(self.impl.outline_layer.path).bounds
        return (bounds.origin.x, bounds.origin.y, bounds.size.width, bounds.size.height)
