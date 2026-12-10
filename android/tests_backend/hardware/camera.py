import shutil
from unittest.mock import Mock

import pytest
from android.graphics import Bitmap, Color, Rect
from android.hardware.camera2 import CameraCharacteristics, CameraMetadata
from android.provider import MediaStore
from androidx.camera.core import CameraSelector, ImageCapture
from com.google.zxing import BarcodeFormat as ZXingBarcodeFormat
from com.google.zxing.qrcode import QRCodeWriter
from java import jarray, jint

from toga.constants import FlashMode
from toga_android.hardware.camera import Camera
from toga_android.widgets.camerapreview import CameraPreview

from .hardware import HardwareProbe


class CameraProbe(HardwareProbe):
    allow_no_camera = False
    request_permission_on_first_use = False

    def __init__(self, monkeypatch, app_probe):
        super().__init__(monkeypatch, app_probe)

        # Mock the camera manager, so there's a back camera with a flash, and a front
        # camera without one.
        def mock_characteristics(camera_id):
            facing, flash = {
                "0": (CameraMetadata.LENS_FACING_BACK, True),
                "1": (CameraMetadata.LENS_FACING_FRONT, False),
            }[camera_id]
            return Mock(
                get=lambda key: (
                    facing if key == CameraCharacteristics.LENS_FACING else flash
                )
            )

        mock_manager = Mock()
        mock_manager.getCameraIdList.return_value = ["0", "1"]
        mock_manager.getCameraCharacteristics = mock_characteristics
        monkeypatch.setattr(self.app.camera._impl, "manager", mock_manager)

        # Mock the controller used by camera previews, so they can run without camera
        # hardware.
        create = CameraPreview.create

        def mock_create(impl):
            create(impl)
            impl.controller = Mock()

        monkeypatch.setattr(CameraPreview, "create", mock_create)

    def cleanup(self):
        # Ensure that after a test runs, there's no shared files.
        shutil.rmtree(self.app.paths.cache / "shared", ignore_errors=True)
        # Clean up any active scan
        if self.app.camera._impl.is_scanning():
            self.app.camera._impl.stop_scanning()

    def known_cameras(self):
        return {
            "0": ("Camera 0 (Back)", True),
            "1": ("Camera 1 (Front)", False),
        }

    def select_other_camera(self):
        pytest.xfail("Android can't programmatically select other cameras")

    def disconnect_cameras(self):
        # Use monkeypatch, so later tests have cameras again.
        self.monkeypatch.setattr(self.app.camera._impl, "has_camera", False)

    def reset_permission(self):
        self._mock_permissions = {}

    def grant_permission(self):
        self._mock_permissions[Camera.CAMERA_PERMISSION] = 1

    def allow_permission(self):
        self._mock_permissions[Camera.CAMERA_PERMISSION] = -1

    def reject_permission(self):
        self._mock_permissions[Camera.CAMERA_PERMISSION] = 0

    async def wait_for_camera(self, device_count=0):
        await self.redraw("Camera view displayed")

    @property
    def shutter_enabled(self):
        # Shutter can't be disabled
        return True

    async def press_shutter_button(self, photo):
        # The activity was started
        self._mock_startActivityForResult.assert_called_once()
        (intent, code), _ = self._mock_startActivityForResult.call_args
        assert intent.getAction() == MediaStore.ACTION_IMAGE_CAPTURE
        self._mock_startActivityForResult.reset_mock()

        # Fake the result of a successful photo being taken.
        output_uri = intent.getExtras().get(MediaStore.EXTRA_OUTPUT)
        shared_suffix = output_uri.getPath()[1:]

        # The shared folder *must* exist as a result of the camera being triggered.
        assert (self.app.paths.cache / shared_suffix).parent.is_dir()
        # Copy the reference file to the location that the camera intent would have
        # populated.
        shutil.copy(
            self.app.paths.app / "resources/photo.png",
            self.app.paths.cache / shared_suffix,
        )
        data = Mock()
        # Activity.RESULT_OK = -1
        self.app._impl._listener.onActivityResult(code, -1, data)

        await self.redraw("Photo taken")

        return await photo, None, None

    async def cancel_photo(self, photo):
        # The activity was started
        self._mock_startActivityForResult.assert_called_once()
        (intent, code), _ = self._mock_startActivityForResult.call_args
        assert intent.getAction() == MediaStore.ACTION_IMAGE_CAPTURE
        self._mock_startActivityForResult.reset_mock()

        # Fake the result of a cancelled photo.
        data = Mock()
        # Activity.RESULT_CANCELLED = 0
        self.app._impl._listener.onActivityResult(code, 0, data)

        await self.redraw("Photo cancelled")

        return await photo

    def _preview_photo_callback(self, preview):
        controller = preview._impl.controller
        # The camera becomes ready, so the photo is taken.
        controller.getInitializationFuture().addListener.call_args.args[0].run()
        _, _, callback = controller.takePicture.call_args.args
        return callback

    async def fail_preview_photo(self, preview, photo):
        """Simulate the camera failing to take a photo through a preview."""
        self._preview_photo_callback(preview).onError(None)
        await self.redraw("Photo failed")
        return await photo

    async def take_preview_photo(self, preview, photo):
        """Simulate the camera delivering a photo taken through a preview.

        Returns the image, and the ID and flash mode of the camera that was used.
        """
        controller = preview._impl.controller
        callback = self._preview_photo_callback(preview)
        # Save the reference photo where the camera would have saved it.
        shutil.copy(
            self.app.paths.app / "resources/photo.png",
            callback.photo_file.getAbsolutePath(),
        )
        callback.onImageSaved(None)
        await self.redraw("Photo taken")

        selector = controller.setCameraSelector.call_args.args[0]
        return (
            await photo,
            {
                CameraSelector.LENS_FACING_BACK: "0",
                CameraSelector.LENS_FACING_FRONT: "1",
            }[selector.getLensFacing()],
            {
                ImageCapture.FLASH_MODE_AUTO: FlashMode.AUTO,
                ImageCapture.FLASH_MODE_ON: FlashMode.ON,
                ImageCapture.FLASH_MODE_OFF: FlashMode.OFF,
            }[controller.setImageCaptureFlashMode.call_args.args[0]],
        )

    def camera_image(self, content):
        """Make an image from the camera, showing a QR code with the given content, or
        nothing if the content is None."""
        size = 300
        bitmap = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        bitmap.eraseColor(jint(Color.WHITE))
        if content is not None:
            # The code is in the middle of the picture, inside any target.
            code_size = size // 2
            code = QRCodeWriter().encode(
                content, ZXingBarcodeFormat.QR_CODE, code_size, code_size
            )
            pixels = [
                Color.BLACK if code.get(x, y) else Color.WHITE
                for y in range(code_size)
                for x in range(code_size)
            ]
            offset = (size - code_size) // 2
            bitmap.setPixels(
                jarray(jint)(pixels), 0, code_size, offset, offset, code_size, code_size
            )

        # The camera is turned, as it is on a phone held upright.
        image = Mock()
        image.getCropRect.return_value = Rect(0, 0, size, size)
        image.getImageInfo.return_value.getRotationDegrees.return_value = 90
        image.toBitmap.return_value = bitmap
        return image

    async def wait_for_scan_start(self):
        # Keep the scan's analyzer, so detections can be simulated after the scan has
        # finished.
        controller = self.app.camera._impl._scan_preview._impl.controller
        self._scan_analyzer = controller.setImageAnalysisAnalyzer.call_args.args[1]
        # The camera doesn't see a barcode at first.
        self._scan_analyzer.analyze(self.camera_image(None))
        await self.redraw("Scanner started")

    async def simulate_scan_detection(self, content):
        self._scan_analyzer.analyze(self.camera_image(content))
        await self.redraw("Barcode detected")

    async def cancel_scan(self):
        # Press the full-screen scanner's Cancel button, which is next to the preview.
        preview = self.app.camera._impl._scan_preview._impl.native
        preview.getParent().getChildAt(1).performClick()
        await self.redraw("Scan cancelled")

    def same_device(self, device, native):
        # Android provides no real camera control; so return all devices as a match
        return True

    def same_flash_mode(self, expected, actual):
        # Android provides no real camera control; so return all devices as a match
        return True
