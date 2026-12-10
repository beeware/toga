import warnings

from rubicon.objc import SEL, Block, NSObject, objc_method

import toga
from toga.constants import BarcodeFormat, FlashMode
from toga.widgets.camerapreview import scan_target

# for classes that need to be monkeypatched for testing
from toga_iOS import libs as iOS
from toga_iOS.libs import (
    AVAuthorizationStatus,
    AVMediaTypeVideo,
    AVMetadataObjectTypeAztecCode,
    AVMetadataObjectTypeCode128Code,
    AVMetadataObjectTypeDataMatrixCode,
    AVMetadataObjectTypeEAN8Code,
    AVMetadataObjectTypeEAN13Code,
    AVMetadataObjectTypePDF417Code,
    AVMetadataObjectTypeQRCode,
    NSBundle,
    UIButton,
    UIColor,
    UIControlEventTouchUpInside,
    UIControlStateNormal,
    UIImagePickerControllerCameraCaptureMode,
    UIImagePickerControllerCameraDevice,
    UIImagePickerControllerCameraFlashMode,
    UIImagePickerControllerSourceTypeCamera,
    UIModalPresentationStyle,
    UIViewAutoresizing,
    UIViewController,
)

BARCODE_FORMAT_MAP = {
    BarcodeFormat.QR: AVMetadataObjectTypeQRCode,
    BarcodeFormat.CODE128: AVMetadataObjectTypeCode128Code,
    BarcodeFormat.EAN13: AVMetadataObjectTypeEAN13Code,
    BarcodeFormat.EAN8: AVMetadataObjectTypeEAN8Code,
    BarcodeFormat.PDF417: AVMetadataObjectTypePDF417Code,
    BarcodeFormat.AZTEC: AVMetadataObjectTypeAztecCode,
    BarcodeFormat.DATA_MATRIX: AVMetadataObjectTypeDataMatrixCode,
}


class CameraDevice:
    def __init__(self, id, name, native):
        self._id = id
        self._name = name
        self.native = native

    def id(self):
        return self._id

    def name(self):
        return self._name

    def has_flash(self):
        return iOS.UIImagePickerController.isFlashAvailableForCameraDevice(self.native)


def native_flash_mode(flash):
    return {
        FlashMode.ON: UIImagePickerControllerCameraFlashMode.On,
        FlashMode.OFF: UIImagePickerControllerCameraFlashMode.Off,
    }.get(flash, UIImagePickerControllerCameraFlashMode.Auto)


# def native_video_quality(quality):
#     return {
#         VideoQuality.HIGH: UIImagePickerControllerQualityType.High,
#         VideoQuality.LOW: UIImagePickerControllerQualityType.Low,
#     }.get(quality, UIImagePickerControllerQualityType.Medium)


class TogaImagePickerDelegate(NSObject):
    @objc_method
    def imagePickerController_didFinishPickingMediaWithInfo_(
        self, picker, info
    ) -> None:
        picker.dismissViewControllerAnimated(True, completion=None)

        image = toga.Image(info["UIImagePickerControllerOriginalImage"])
        self.result.set_result(image)

    @objc_method
    def imagePickerControllerDidCancel_(self, picker) -> None:
        picker.dismissViewControllerAnimated(True, completion=None)
        self.result.set_result(None)


class TogaCameraScannerDelegate(NSObject):
    @objc_method
    def metadataOutput_didOutputMetadataObjects_fromConnection_(
        self, output, metadata_objects, connection
    ) -> None:
        # Only barcode types are requested, so every object is a barcode. A barcode
        # whose content isn't text has no string value, and is ignored.
        contents = [str(obj.stringValue) for obj in metadata_objects if obj.stringValue]
        for content in contents:
            self.camera._handle_detection(content)

    @objc_method
    def cancelScanning_(self, sender) -> None:
        self.camera.stop_scanning()


class Camera:
    def __init__(self, interface):
        self.interface = interface

        if NSBundle.mainBundle.objectForInfoDictionaryKey("NSCameraUsageDescription"):
            self._scan_preview = None
            self._scan_controller = None
            self._scan_delegate = None
            self._scan_future = None
            self._scan_continuous = False
            self._scanner_preview = None

            if iOS.UIImagePickerController.isSourceTypeAvailable(
                UIImagePickerControllerSourceTypeCamera
            ):
                self.native = iOS.UIImagePickerController.new()
                self.native.sourceType = UIImagePickerControllerSourceTypeCamera
                self.delegate_link = TogaImagePickerDelegate.new()
                self.native.delegate = self.delegate_link
            else:
                self.native = None
        else:  # pragma: no cover
            # The app doesn't have the NSCameraUsageDescription key (e.g., via
            # `permission.camera` in Briefcase). No-cover because we can't manufacture
            # this condition in testing.
            raise RuntimeError(
                "Application metadata does not declare that the "
                "app will use the camera."
            )

    def has_permission(self, allow_unknown=False):
        if allow_unknown:
            valid_values = {
                AVAuthorizationStatus.Authorized.value,
                AVAuthorizationStatus.NotDetermined.value,
            }
        else:
            valid_values = {AVAuthorizationStatus.Authorized.value}

        return (
            iOS.AVCaptureDevice.authorizationStatusForMediaType(AVMediaTypeVideo)
            in valid_values
        )

    def request_permission(self, future):
        # This block is invoked when the permission is granted; however, permission is
        # granted from a different (inaccessible) thread, so it isn't picked up by
        # coverage.
        def permission_complete(result) -> None:
            future.set_result(result)

        iOS.AVCaptureDevice.requestAccessForMediaType(
            AVMediaTypeVideo, completionHandler=Block(permission_complete, None, bool)
        )

    def get_devices(self):
        return (
            [
                CameraDevice(
                    id="Rear",
                    name="Rear",
                    native=UIImagePickerControllerCameraDevice.Rear,
                )
            ]
            if iOS.UIImagePickerController.isCameraDeviceAvailable(
                UIImagePickerControllerCameraDevice.Rear
            )
            else []
        ) + (
            [
                CameraDevice(
                    id="Front",
                    name="Front",
                    native=UIImagePickerControllerCameraDevice.Front,
                )
            ]
            if iOS.UIImagePickerController.isCameraDeviceAvailable(
                UIImagePickerControllerCameraDevice.Front
            )
            else []
        )

    def take_photo(self, result, device, flash, preview):
        if preview is not None:
            if not self.has_permission(allow_unknown=True):
                raise PermissionError("App does not have permission to take photos")
            preview._impl.take_photo(result, flash)
        elif self.native is None:
            warnings.warn("No camera is available", stacklevel=2)
            result.set_result(None)
        elif self.has_permission(allow_unknown=True):
            # Configure the controller to take a photo
            self.native.cameraCaptureMode = (
                UIImagePickerControllerCameraCaptureMode.Photo
            )

            self.native.showsCameraControls = True
            self.native.cameraDevice = (
                device._impl.native
                if device
                else UIImagePickerControllerCameraDevice.Rear
            )
            self.native.cameraFlashMode = native_flash_mode(flash)

            # Attach the result to the delegate
            self.native.delegate.result = result

            # Show the pane
            (
                toga.App.app.current_window._impl.native.rootViewController
            ).presentViewController(self.native, animated=True, completion=None)
        else:
            raise PermissionError("App does not have permission to take photos")

    def is_scanning(self):
        return self._scan_preview is not None

    def start_scanning(self, future, device, code_types, continuous, preview):
        if not self.has_permission(allow_unknown=True):
            raise PermissionError("App does not have permission to take photos")

        delegate = TogaCameraScannerDelegate.alloc().init()
        delegate.camera = self

        if preview is None:
            # Show a full-screen scanner, with a preview of its own. The preview is
            # kept for later scans, because its view outlives the scan while the
            # scanner is being dismissed.
            if self._scanner_preview is None:
                self._scanner_preview = toga.CameraPreview()
            preview = self._scanner_preview
            preview.device = device
            preview.target = scan_target(code_types)
            controller = self._build_scan_ui(preview, delegate)
        else:
            controller = None

        if preview._impl.start(permission_requested=True):
            self._scan_preview = preview
            self._scan_controller = controller
            self._scan_future = future
            self._scan_continuous = continuous
            self._scan_delegate = delegate

            preview._impl.start_scanning(
                delegate,
                [BARCODE_FORMAT_MAP[code_type] for code_type in code_types],
            )
            if controller is not None:
                root = toga.App.app.current_window._impl.native.rootViewController
                root.presentViewController(controller, animated=True, completion=None)
        else:
            warnings.warn("No camera is available", stacklevel=2)
            future.set_result(None)

    def _build_scan_ui(self, preview, delegate):
        controller = UIViewController.alloc().init()
        # Present full screen, so the scanner can't be swiped away without a result.
        controller.modalPresentationStyle = UIModalPresentationStyle.FullScreen

        preview_view = preview._impl.native
        preview_view.translatesAutoresizingMaskIntoConstraints = True
        preview_view.autoresizingMask = (
            UIViewAutoresizing.FlexibleWidth | UIViewAutoresizing.FlexibleHeight
        )
        preview_view.frame = controller.view.bounds
        controller.view.addSubview(preview_view)

        cancel_button = UIButton.buttonWithType(0)
        cancel_button.setTitle("Cancel", forState=UIControlStateNormal)
        cancel_button.setTitleColor(UIColor.whiteColor, forState=UIControlStateNormal)
        cancel_button.addTarget(
            delegate,
            action=SEL("cancelScanning:"),
            forControlEvents=UIControlEventTouchUpInside,
        )
        cancel_button.translatesAutoresizingMaskIntoConstraints = False
        controller.view.addSubview(cancel_button)
        safe_area = controller.view.safeAreaLayoutGuide
        cancel_button.topAnchor.constraintEqualToAnchor(
            safe_area.topAnchor, constant=16
        ).active = True
        cancel_button.leadingAnchor.constraintEqualToAnchor(
            safe_area.leadingAnchor, constant=16
        ).active = True

        return controller

    def stop_scanning(self):
        self._finish_scan(None)

    def _finish_scan(self, result):
        if self._scan_preview is not None:
            self._scan_preview._impl.stop_scanning()
            if self._scan_controller is not None:
                self._scan_controller.dismissViewControllerAnimated(
                    True, completion=None
                )
            self._scan_future.set_result(result)

            self._scan_preview = None
            self._scan_controller = None
            self._scan_future = None
            self._scan_delegate = None

    def _handle_detection(self, content):
        # A detection may already be queued when scanning stops.
        if self.is_scanning():
            self.interface.on_detection(content=content)
            if not self._scan_continuous:
                self._finish_scan(content)
