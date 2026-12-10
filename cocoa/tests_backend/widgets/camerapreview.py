from toga_cocoa.widgets.camerapreview import TogaCameraPreview

from .base import SimpleProbe


class CameraPreviewProbe(SimpleProbe):
    native_class = TogaCameraPreview

    @property
    def target_frame(self):
        if self.impl.outline_layer.hidden:
            return None
        frame = self.impl.outline_layer.frame
        return (frame.origin.x, frame.origin.y, frame.size.width, frame.size.height)
