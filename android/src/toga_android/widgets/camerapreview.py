import pathlib
import warnings
import weakref

from android.graphics import Color, Paint, Path
from android.graphics.drawable import LayerDrawable, ShapeDrawable
from android.graphics.drawable.shapes import PathShape
from android.view import View
from androidx.camera.core import CameraSelector, ImageCapture
from androidx.camera.view import LifecycleCameraController, PreviewView
from androidx.core.content import ContextCompat
from java import dynamic_proxy, jint
from java.io import File

import toga
from toga.constants import FlashMode
from toga.widgets.camerapreview import target_frame

from ..libs.events import PythonRunnable
from .base import Widget


def native_flash_mode(flash):
    return {
        FlashMode.ON: ImageCapture.FLASH_MODE_ON,
        FlashMode.OFF: ImageCapture.FLASH_MODE_OFF,
    }.get(flash, ImageCapture.FLASH_MODE_AUTO)


class TogaImageSavedCallback(dynamic_proxy(ImageCapture.OnImageSavedCallback)):
    def __init__(self, result, photo_file):
        super().__init__()
        self.result = result
        self.photo_file = photo_file

    def onImageSaved(self, output):
        photo_path = pathlib.Path(self.photo_file.getAbsolutePath())
        self.result.set_result(toga.Image(photo_path.read_bytes()))
        photo_path.unlink()

    def onError(self, exception):
        self.photo_file.delete()
        self.result.set_result(None)


class TogaAttachStateListener(dynamic_proxy(View.OnAttachStateChangeListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onViewAttachedToWindow(self, view):
        # Only start the camera if the app already has permission; showing a
        # preview shouldn't ask for permission.
        self.impl.start()

    def onViewDetachedFromWindow(self, view):
        self.impl.stop()


class CameraPreview(Widget):
    def create(self):
        self.native = PreviewView(self._native_activity)

        # The controller connects the camera to the preview, and stops and restarts
        # the camera when the app moves to and from the background.
        self.controller = LifecycleCameraController(self._native_activity)
        self.native.setController(self.controller)

        self.native.addOnAttachStateChangeListener(TogaAttachStateListener(self))

        # The size of the widget, in CSS pixels.
        self.size = (0, 0)
        self.outline_path = Path()

    def set_device(self, device):
        # CameraX chooses a camera by the direction it faces. Android's camera
        # directions have the same values as CameraX's. If the camera is running, it
        # switches to the new camera.
        self.controller.setCameraSelector(
            CameraSelector.Builder()
            .requireLensFacing(device._impl.lens_facing())
            .build()
            if device
            else CameraSelector.DEFAULT_BACK_CAMERA
        )

    def set_target(self, target):
        self.draw_target()

    def set_bounds(self, x, y, width, height):
        super().set_bounds(x, y, width, height)
        self.size = (width, height)
        self.draw_target()

    def start(self, permission_requested=False):
        """Start the camera.

        The camera only starts if the app has permission to use it. Android never asks
        for permission when the camera starts, so `permission_requested` has no effect.

        Returns True if the camera is running; False if it can't start.
        """
        camera = toga.App.app.camera._impl
        if camera.has_camera and camera.has_permission():
            self.controller.bindToLifecycle(self._native_activity)
            return True
        return False

    def stop(self):
        self.controller.unbind()

    def take_photo(self, result, flash):
        if self.start(permission_requested=True):
            # The photo can only be taken once the camera is ready.
            self.controller.getInitializationFuture().addListener(
                PythonRunnable(lambda: self.capture_photo(result, flash)),
                ContextCompat.getMainExecutor(self._native_activity),
            )
        else:
            warnings.warn("No camera is available", stacklevel=3)
            result.set_result(None)

    def capture_photo(self, result, flash):
        self.controller.setImageCaptureFlashMode(native_flash_mode(flash))
        photo_file = File.createTempFile(
            "camera", ".jpg", self._native_activity.getCacheDir()
        )
        self.controller.takePicture(
            ImageCapture.OutputFileOptions.Builder(photo_file).build(),
            ContextCompat.getMainExecutor(self._native_activity),
            TogaImageSavedCallback(result, photo_file),
        )

    def draw_target(self):
        target = self.interface.target
        if target is None:
            self.native.setForeground(None)
        else:
            # The target is drawn in CSS pixels, as two shapes: the dimmed picture
            # around the target, and the target's outline. The shapes are scaled to
            # fit the widget.
            width, height = self.size
            x, y, target_width, target_height = target_frame(target, width, height)

            self.outline_path = Path()
            self.outline_path.addRect(
                x, y, x + target_width, y + target_height, Path.Direction.CW
            )
            outline = ShapeDrawable(PathShape(self.outline_path, width, height))
            # Colors must be passed as int; a long is read as a color in another
            # color space.
            outline.getPaint().setColor(jint(Color.WHITE))
            outline.getPaint().setStyle(Paint.Style.STROKE)
            outline.getPaint().setStrokeWidth(2)

            # The dimmed area is drawn as the whole picture plus the target; with the
            # even-odd rule, the target is left as a hole.
            dim_path = Path(self.outline_path)
            dim_path.addRect(0, 0, width, height, Path.Direction.CW)
            dim_path.setFillType(Path.FillType.EVEN_ODD)
            dim = ShapeDrawable(PathShape(dim_path, width, height))
            dim.getPaint().setColor(jint(Color.argb(128, 0, 0, 0)))

            self.native.setForeground(LayerDrawable([dim, outline]))
