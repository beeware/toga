from .base import Widget


class CameraPreview(Widget):
    def create(self):
        self._action("create CameraPreview")

    def set_device(self, device):
        self._set_value("device", device)

    def set_target(self, target):
        self._set_value("target", target)
