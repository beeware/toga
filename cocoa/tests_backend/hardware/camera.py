from unittest.mock import Mock

from rubicon.objc import NSObject, ObjCClass, objc_method, objc_property

from toga.constants import FlashMode
from toga_cocoa import libs as cocoa
from toga_cocoa.hardware.camera import TogaCameraWindow
from toga_cocoa.libs import (
    AVAuthorizationStatus,
    AVCaptureFlashMode,
    AVCaptureVideoPreviewLayer,
    AVMediaTypeVideo,
    NSData,
)

from ..app import AppProbe

NSError = ObjCClass("NSError")


class MockBarcode(NSObject):
    # A stand-in for AVMetadataMachineReadableCodeObject.
    stringValue = objc_property()


class MockCapturePhoto(NSObject):
    # A stand-in for AVCapturePhoto.
    @objc_method
    def fileDataRepresentation(self):
        return self.data


class CameraProbe(AppProbe):
    allow_no_camera = True
    request_permission_on_first_use = True

    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)

        self.monkeypatch = monkeypatch

        # A mocked permissions table. The key is the media type; the value is True
        # if permission has been granted, False if it has be denied. A missing value
        # will be turned into a grant if permission is requested.
        self._mock_permissions = {}

        # Mock AVCaptureDevice
        # 2 devices installed. Camera 1 has a flash; camera 2 does not.
        self._mock_AVCaptureDevice = Mock()

        self._mock_camera_1 = Mock(uniqueID="camera-1", localizedName="Camera 1")
        self._mock_camera_1.isFlashAvailable.return_value = True

        self._mock_camera_2 = Mock(uniqueID="camera-2", localizedName="Camera 2")
        self._mock_camera_2.isFlashAvailable.return_value = False

        self._mock_AVCaptureDevice.devicesWithMediaType.return_value = [
            self._mock_camera_1,
            self._mock_camera_2,
        ]
        self._mock_AVCaptureDevice.defaultDeviceWithMediaType.return_value = (
            self._mock_camera_1
        )

        def _mock_auth_status(media_type):
            try:
                return {
                    1: AVAuthorizationStatus.Authorized.value,
                    0: AVAuthorizationStatus.Denied.value,
                }[self._mock_permissions[str(media_type)]]
            except KeyError:
                return AVAuthorizationStatus.NotDetermined.value

        self._mock_AVCaptureDevice.authorizationStatusForMediaType = _mock_auth_status

        def _mock_request_access(media_type, completionHandler):
            # Fire completion handler
            try:
                self._mock_permissions[str(media_type)] = abs(
                    self._mock_permissions[str(media_type)]
                )
                result = bool(self._mock_permissions[str(media_type)])
            except KeyError:
                # If there's no explicit permission, it's a denial
                self._mock_permissions[str(media_type)] = 0
                result = False
            completionHandler.func(result)

        self._mock_AVCaptureDevice.requestAccessForMediaType = _mock_request_access

        monkeypatch.setattr(cocoa, "AVCaptureDevice", self._mock_AVCaptureDevice)

        # Mock AVCaptureDeviceInput
        self._mock_AVCaptureDeviceInput = Mock()

        def _mock_deviceInput(device, error):
            return Mock(device=device)

        self._mock_AVCaptureDeviceInput.deviceInputWithDevice = _mock_deviceInput

        monkeypatch.setattr(
            cocoa, "AVCaptureDeviceInput", self._mock_AVCaptureDeviceInput
        )

        # Mock AVCapturePhotoSettings
        self._mock_AVCapturePhotoSettings = Mock()

        self._mock_photoSettings = Mock()
        self._mock_AVCapturePhotoSettings.photoSettings.return_value = (
            self._mock_photoSettings
        )

        monkeypatch.setattr(
            cocoa, "AVCapturePhotoSettings", self._mock_AVCapturePhotoSettings
        )

        # Mock creation of a camera Session
        def _mock_camera_session(window, device, flash):
            def _addInput(input):
                window.camera_session.inputs.append(input)

            def _removeInput(input):
                window.camera_session.inputs.remove(input)

            window.camera_session = Mock(
                inputs=[],
                outputs=[Mock()],
                addInput=_addInput,
                removeInput=_removeInput,
            )

            window._enable_camera(device, flash)

        monkeypatch.setattr(
            TogaCameraWindow, "create_camera_session", _mock_camera_session
        )

        # Mock the capture session used by camera previews, so they can run without
        # camera hardware. The preview layer must be a real layer, but it doesn't
        # need a session.
        monkeypatch.setattr(cocoa, "AVCaptureSession", Mock())
        monkeypatch.setattr(cocoa, "AVCaptureMetadataOutput", Mock())
        mock_AVCaptureVideoPreviewLayer = Mock()
        mock_AVCaptureVideoPreviewLayer.layerWithSession = lambda session: (
            AVCaptureVideoPreviewLayer.layer()
        )
        monkeypatch.setattr(
            cocoa, "AVCaptureVideoPreviewLayer", mock_AVCaptureVideoPreviewLayer
        )
        mock_AVCapturePhotoOutput = Mock()
        # The camera supports every flash mode.
        mock_AVCapturePhotoOutput.alloc().init().supportedFlashModes = [0, 1, 2]
        monkeypatch.setattr(cocoa, "AVCapturePhotoOutput", mock_AVCapturePhotoOutput)

        # A sample photo
        self.photo = MockCapturePhoto.alloc().init()
        self.photo.data = NSData.dataWithContentsOfFile(
            str(self.app.paths.app / "resources/photo.png")
        )

    def cleanup(self):
        # Ensure there are no open camrea preview windows at the end of a test.
        for window in self.app.camera._impl.preview_windows:
            window.interface.close()
        # Clean up any active scanner
        if self.app.camera._impl.is_scanning():
            self.app.camera._impl.stop_scanning()

    def known_cameras(self):
        return {
            "camera-1": ("Camera 1", True),
            "camera-2": ("Camera 2", False),
        }

    def select_other_camera(self):
        device = self.app.camera.devices[1]
        self.app.camera._impl.preview_windows[0].device_select.value = device
        return device

    def disconnect_cameras(self):
        self._mock_AVCaptureDevice.devicesWithMediaType.return_value = []
        self._mock_AVCaptureDevice.defaultDeviceWithMediaType.return_value = None

    def reset_permission(self):
        self._mock_permissions = {}

    def grant_permission(self):
        self._mock_permissions[str(AVMediaTypeVideo)] = 1

    def allow_permission(self):
        self._mock_permissions[str(AVMediaTypeVideo)] = -1

    def reject_permission(self):
        self._mock_permissions[str(AVMediaTypeVideo)] = 0

    async def wait_for_camera(self, device_count=2):
        # A short delay is needed to ensure that the window fully creates.
        await self.redraw("Camera view displayed", delay=0.1)

        # Session has been started, and there are devices
        window = self.app.camera._impl.preview_windows[0]
        window.camera_session.startRunning.assert_called_once_with()

        assert len(window.device_select.items) == device_count

    @property
    def shutter_enabled(self):
        return self.app.camera._impl.preview_windows[0].shutter_button.enabled

    async def press_shutter_button(self, photo):
        window = self.app.camera._impl.preview_windows[0]
        device_used = window.camera_session.inputs[0].device
        # The shutter button should be enabled
        assert self.shutter_enabled

        # Press the shutter button
        window.take_photo(None)
        await self.redraw("Shutter pressed")

        # Photo settings were created with the right flash mode
        self._mock_AVCapturePhotoSettings.photoSettings.assert_called_once_with()
        self._mock_AVCapturePhotoSettings.photoSettings.reset_mock()
        flash_mode = self._mock_photoSettings.flashMode

        # The capture mechanism was invoked
        output = window.camera_session.outputs[0]
        output.capturePhotoWithSettings.assert_called_once_with(
            self._mock_photoSettings,
            delegate=window.camera_session,
        )
        output.capturePhotoWithSettings.reset_mock()

        # Fake the result of a successful photo being taken
        image_data = (self.app.paths.app / "resources/photo.png").read_bytes()

        result = Mock()
        result.fileDataRepresentation.return_value = Mock(
            bytes=image_data, length=len(image_data)
        )

        window.photo_taken(result)

        # The window has been closed and the session ended
        assert window.closed
        window.camera_session.stopRunning.assert_called_once_with()
        window.camera_session.stopRunning.reset_mock()
        assert window not in self.app.camera._impl.preview_windows

        return await photo, device_used, flash_mode

    async def cancel_photo(self, photo):
        window = self.app.camera._impl.preview_windows[0]

        # Trigger a user close of the camera window
        window.on_close()
        await self.redraw("Photo cancelled")

        # The window has been closed and the session ended
        assert window.closed
        window.camera_session.stopRunning.assert_called_once_with()
        assert window not in self.app.camera._impl.preview_windows

        return await photo

    def same_device(self, device, native):
        if device is None:
            return self._mock_camera_1 == native
        else:
            return device._impl.native == native

    def same_flash_mode(self, expected, actual):
        return (
            expected
            == {
                AVCaptureFlashMode.Auto: FlashMode.AUTO,
                AVCaptureFlashMode.On: FlashMode.ON,
                AVCaptureFlashMode.Off: FlashMode.OFF,
            }[actual]
        )

    async def fail_preview_photo(self, preview, photo):
        """Simulate the camera failing to take a photo through a preview."""
        preview._impl.photo_delegate.captureOutput_didFinishProcessingPhoto_error_(
            None, None, NSError.errorWithDomain("Camera", code=42, userInfo=None)
        )
        await self.redraw("Photo failed")
        return await photo

    async def take_preview_photo(self, preview, photo):
        """Simulate the camera delivering a photo taken through a preview.

        Returns the image, and the ID and flash mode of the camera that was used.
        """
        device = preview._impl.device_input.device
        flash_mode = self._mock_photoSettings.flashMode
        preview._impl.photo_delegate.captureOutput_didFinishProcessingPhoto_error_(
            None, self.photo, None
        )
        await self.redraw("Photo taken")

        return (
            await photo,
            str(device.uniqueID),
            {0: FlashMode.OFF, 1: FlashMode.ON, 2: FlashMode.AUTO}[flash_mode],
        )

    async def wait_for_scan_start(self):
        # Keep the scan's delegate, so detections can be simulated after the scan
        # has finished.
        self._scan_delegate = self.app.camera._impl._scan_delegate
        await self.redraw("Scanner started", delay=0.1)

    async def simulate_scan_detection(self, content):
        barcode = MockBarcode.alloc().init()
        barcode.stringValue = content
        self._scan_delegate.metadataOutput_didOutputMetadataObjects_fromConnection_(
            None, [barcode], None
        )
        await self.redraw("Barcode detected")

    async def cancel_scan(self):
        # Press the scanner window's Cancel button.
        window = self.app.camera._impl._scan_window
        window.cancel_button._impl.native.performClick(None)
        await self.redraw("Scan cancelled")
