import pathlib
import warnings
import weakref

from android.graphics import Bitmap, Color, Matrix, Paint, Path
from android.graphics.drawable import LayerDrawable, ShapeDrawable
from android.graphics.drawable.shapes import PathShape
from android.view import View
from androidx.camera.core import CameraSelector, ImageAnalysis, ImageCapture
from androidx.camera.view import LifecycleCameraController, PreviewView
from androidx.core.content import ContextCompat
from com.google.zxing import (
    BarcodeFormat as ZXingBarcodeFormat,
    BinaryBitmap,
    DecodeHintType,
    MultiFormatReader,
    ReaderException,
    RGBLuminanceSource,
)
from com.google.zxing.common import HybridBinarizer
from java import dynamic_proxy, jarray, jint
from java.io import File
from java.util import Arrays, HashMap
from java.util.concurrent import Executors

import toga
from toga.constants import BarcodeFormat, FlashMode
from toga.widgets.camerapreview import target_frame

from ..libs.events import PythonRunnable
from .base import Widget

ZXING_FORMATS = {
    BarcodeFormat.QR: ZXingBarcodeFormat.QR_CODE,
    BarcodeFormat.CODE128: ZXingBarcodeFormat.CODE_128,
    BarcodeFormat.EAN13: ZXingBarcodeFormat.EAN_13,
    BarcodeFormat.EAN8: ZXingBarcodeFormat.EAN_8,
    BarcodeFormat.PDF417: ZXingBarcodeFormat.PDF_417,
    BarcodeFormat.AZTEC: ZXingBarcodeFormat.AZTEC,
    BarcodeFormat.DATA_MATRIX: ZXingBarcodeFormat.DATA_MATRIX,
}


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


class TogaBarcodeAnalyzer(dynamic_proxy(ImageAnalysis.Analyzer)):
    def __init__(self, impl, on_detection, code_types):
        super().__init__()
        # The analyzer keeps the preview alive while it's scanning, because a
        # full-screen scanner's preview can be discarded while an image is being
        # analyzed. Stopping the scan removes the analyzer, so this isn't a lasting
        # reference cycle.
        self.impl = impl
        self.on_detection = on_detection
        self.main_executor = ContextCompat.getMainExecutor(impl._native_activity)

        hints = HashMap()
        hints.put(
            DecodeHintType.POSSIBLE_FORMATS,
            Arrays.asList(*[ZXING_FORMATS[code_type] for code_type in code_types]),
        )
        self.reader = MultiFormatReader()
        self.reader.setHints(hints)

    def analyze(self, image):
        # Images are analyzed in the background; detections are handled on the main
        # thread.
        try:
            content = self.decode(image)
        finally:
            image.close()
        if content:
            self.main_executor.execute(
                PythonRunnable(lambda: self.on_detection(content))
            )

    def decode(self, image):
        """Return the content of the barcode in the image, or None if there isn't
        one."""
        # The image is in the camera's orientation. Scan it upright, so long barcodes
        # are horizontal, and only scan inside the target, if there is one.
        crop = image.getCropRect()
        rotation = image.getImageInfo().getRotationDegrees()
        turned = rotation % 180 != 0
        width, height = (
            (crop.height(), crop.width()) if turned else (crop.width(), crop.height())
        )
        target = self.impl.interface.target
        x, y, width, height = (
            target_frame(target, width, height) if target else (0, 0, width, height)
        )
        # The target is centered, so in the camera's orientation, its axes are swapped.
        x, y, width, height = (y, x, height, width) if turned else (x, y, width, height)

        upright = Matrix()
        upright.postRotate(rotation)
        bitmap = Bitmap.createBitmap(
            image.toBitmap(),
            crop.left + int(x),
            crop.top + int(y),
            int(width),
            int(height),
            upright,
            False,
        )

        width, height = bitmap.getWidth(), bitmap.getHeight()
        pixels = jarray(jint)(width * height)
        bitmap.getPixels(pixels, 0, width, 0, 0, width, height)
        try:
            result = self.reader.decodeWithState(
                BinaryBitmap(HybridBinarizer(RGBLuminanceSource(width, height, pixels)))
            )
        except ReaderException:
            return None
        return result.getText()


class TogaPreviewListener(
    dynamic_proxy(View.OnAttachStateChangeListener, View.OnLayoutChangeListener)
):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onViewAttachedToWindow(self, view):
        # Only start the camera if the app already has permission; showing a
        # preview shouldn't ask for permission.
        self.impl.start()

    def onViewDetachedFromWindow(self, view):
        self.impl.stop()

    def onLayoutChange(self, view, *bounds):
        # The target is drawn to fit the preview, whether or not the preview is laid
        # out by Toga.
        self.impl.draw_target()


class CameraPreview(Widget):
    def create(self):
        self.native = PreviewView(self._native_activity)

        # The controller connects the camera to the preview, and stops and restarts
        # the camera when the app moves to and from the background.
        self.controller = LifecycleCameraController(self._native_activity)
        self.native.setController(self.controller)

        listener = TogaPreviewListener(self)
        self.native.addOnAttachStateChangeListener(listener)
        self.native.addOnLayoutChangeListener(listener)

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

    def start_scanning(self, on_detection, code_types):
        """Start detecting barcodes. The camera must be running."""
        self.scan_executor = Executors.newSingleThreadExecutor()
        self.controller.setImageAnalysisAnalyzer(
            self.scan_executor, TogaBarcodeAnalyzer(self, on_detection, code_types)
        )

    def stop_scanning(self):
        self.controller.clearImageAnalysisAnalyzer()
        self.scan_executor.shutdown()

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
            width = self.scale_out(self.native.getWidth())
            height = self.scale_out(self.native.getHeight())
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
