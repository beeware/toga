from unittest.mock import Mock

from rubicon.objc import NSObject, ObjCClass, objc_method, objc_property

import toga
from toga.constants import FlashMode
from toga_iOS import libs as iOS
from toga_iOS.hardware.camera import Camera
from toga_iOS.libs import (
    AVAuthorizationStatus,
    AVCaptureVideoPreviewLayer,
    AVMediaTypeVideo,
    NSData,
    UIImagePickerControllerCameraCaptureMode,
    UIImagePickerControllerCameraDevice,
    UIImagePickerControllerCameraFlashMode,
    UIImagePickerControllerSourceTypeCamera,
    UIViewController,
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
    allow_no_camera = False
    request_permission_on_first_use = True

    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)

        self.monkeypatch = monkeypatch

        # A mocked permissions table. The key is the media type; the value is True
        # if permission has been granted, False if it has be denied. A missing value
        # will be turned into a grant if permission is requested.
        self._mock_permissions = {}

        # Mock AVCaptureDevice
        self._mock_AVCaptureDevice = Mock()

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

        monkeypatch.setattr(iOS, "AVCaptureDevice", self._mock_AVCaptureDevice)

        # Mock UIImagePickerController
        self._mock_UIImagePickerController = Mock()

        # On x86, the simulator crashes if you try to set the sourceType
        # for the picker, because the simulator doesn't support that source type.
        # On ARM, the hardware will let you show the dialog, but logs multiple errors.
        # Avoid the problem by using a neutral UIViewController. This also allows
        # us to mock behaviors that we can't do programmatically, like changing
        # the camera while the view is displayed.
        self._mock_picker = UIViewController.new()
        self._mock_UIImagePickerController.new.return_value = self._mock_picker

        # Simulate both cameras being available
        self._mock_UIImagePickerController.isCameraDeviceAvailable.return_value = True

        # Ensure the controller says that the camera source type is available.
        self._mock_UIImagePickerController.isSourceTypeAvailable.return_value = True

        # Flash is available on the rear camera
        def _mock_flash_available(device):
            return device == UIImagePickerControllerCameraDevice.Rear

        self._mock_UIImagePickerController.isFlashAvailableForCameraDevice = (
            _mock_flash_available
        )

        monkeypatch.setattr(
            iOS, "UIImagePickerController", self._mock_UIImagePickerController
        )

        # Mock the capture session used by camera previews, so they can run without
        # camera hardware. The preview layer must be a real layer, but it doesn't
        # need a session.
        monkeypatch.setattr(iOS, "AVCaptureSession", Mock())
        monkeypatch.setattr(iOS, "AVCaptureDeviceInput", Mock())
        monkeypatch.setattr(iOS, "AVCaptureMetadataOutput", Mock())
        mock_AVCaptureVideoPreviewLayer = Mock()
        mock_AVCaptureVideoPreviewLayer.layerWithSession = lambda session: (
            AVCaptureVideoPreviewLayer.layer()
        )
        monkeypatch.setattr(
            iOS, "AVCaptureVideoPreviewLayer", mock_AVCaptureVideoPreviewLayer
        )
        mock_AVCapturePhotoOutput = Mock()
        # The camera supports every flash mode.
        mock_AVCapturePhotoOutput.alloc().init().supportedFlashModes = [0, 1, 2]
        monkeypatch.setattr(iOS, "AVCapturePhotoOutput", mock_AVCapturePhotoOutput)

        # Load an image that can be used as a sample photo
        self.camera_image = toga.Image("resources/photo.png")
        self.photo = MockCapturePhoto.alloc().init()
        self.photo.data = NSData.dataWithContentsOfFile(
            str(self.app.paths.app / "resources/photo.png")
        )

    def cleanup(self):
        try:
            picker = self.app.camera._impl.native
            result = picker.delegate.result
            if not result.future.done():
                picker.delegate.imagePickerControllerDidCancel(picker)
        except AttributeError:
            pass
        # Clean up any active scanner
        try:
            if self.app.camera._impl.is_scanning():
                self.app.camera._impl.stop_scanning()
        except (NotImplementedError, AttributeError):
            pass

    def known_cameras(self):
        return {
            "Rear": ("Rear", True),
            "Front": ("Front", False),
        }

    def select_other_camera(self):
        other = self.app.camera.devices[1]
        self.app.camera._impl.native.cameraDevice = other._impl.native
        return other

    def disconnect_cameras(self):
        # Set the source type as *not* available and re-create the Camera impl. Use
        # monkeypatch so later tests get the original impl back.
        self._mock_UIImagePickerController.isSourceTypeAvailable.return_value = False
        self.monkeypatch.setattr(self.app.camera, "_impl", Camera(self.app.camera))
        # Previews can't find a camera either.
        self._mock_AVCaptureDevice.defaultDeviceWithDeviceType.return_value = None

    def reset_permission(self):
        self._mock_permissions = {}

    def grant_permission(self):
        self._mock_permissions[str(AVMediaTypeVideo)] = 1

    def allow_permission(self):
        self._mock_permissions[str(AVMediaTypeVideo)] = -1

    def reject_permission(self):
        self._mock_permissions[str(AVMediaTypeVideo)] = 0

    async def wait_for_camera(self, device_count=0):
        await self.redraw("Camera view displayed", delay=0.5)

    @property
    def shutter_enabled(self):
        # Shutter can't be disabled
        return True

    async def press_shutter_button(self, photo):
        # The camera picker was correctly configured
        picker = self.app.camera._impl.native
        assert picker.sourceType == UIImagePickerControllerSourceTypeCamera
        assert (
            picker.cameraCaptureMode == UIImagePickerControllerCameraCaptureMode.Photo
        )

        # Fake the result of a successful photo being taken
        picker.delegate.imagePickerController(
            picker,
            didFinishPickingMediaWithInfo={
                "UIImagePickerControllerOriginalImage": self.camera_image._impl.native
            },
        )

        await self.redraw("Photo taken", delay=0.5)

        return await photo, picker.cameraDevice, picker.cameraFlashMode

    async def cancel_photo(self, photo):
        # The camera picker was correctly configured
        picker = self.app.camera._impl.native
        assert picker.sourceType == UIImagePickerControllerSourceTypeCamera
        assert (
            picker.cameraCaptureMode == UIImagePickerControllerCameraCaptureMode.Photo
        )

        # Fake the result of a cancelling the photo
        picker.delegate.imagePickerControllerDidCancel(picker)

        await self.redraw("Photo cancelled", delay=0.5)

        return await photo

    def same_device(self, device, native):
        if device is None:
            return native == UIImagePickerControllerCameraDevice.Rear
        else:
            return device._impl.native == native

    def same_flash_mode(self, expected, actual):
        return (
            expected
            == {
                UIImagePickerControllerCameraFlashMode.Auto: FlashMode.AUTO,
                UIImagePickerControllerCameraFlashMode.On: FlashMode.ON,
                UIImagePickerControllerCameraFlashMode.Off: FlashMode.OFF,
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
        settings = preview._impl.photo_output.capturePhotoWithSettings.call_args.args[0]
        position = self._mock_AVCaptureDevice.defaultDeviceWithDeviceType.call_args
        preview._impl.photo_delegate.captureOutput_didFinishProcessingPhoto_error_(
            None, self.photo, None
        )
        await self.redraw("Photo taken")

        return (
            await photo,
            {1: "Rear", 2: "Front"}[position.kwargs["position"]],
            {0: FlashMode.OFF, 1: FlashMode.ON, 2: FlashMode.AUTO}[settings.flashMode],
        )

    async def wait_for_scan_start(self):
        # Keep the scan's delegate, so detections can be simulated after the scan
        # has finished.
        self._scan_delegate = self.app.camera._impl._scan_delegate
        await self.redraw("Scanner started", delay=0.5)

    async def simulate_scan_detection(self, content):
        barcode = MockBarcode.alloc().init()
        barcode.stringValue = content
        self._scan_delegate.metadataOutput_didOutputMetadataObjects_fromConnection_(
            None, [barcode], None
        )
        await self.redraw("Barcode detected")

    async def cancel_scan(self):
        # Press the scanner's Cancel button.
        self._scan_delegate.cancelScanning_(None)
        await self.redraw("Scan cancelled", delay=0.5)
