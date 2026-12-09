import warnings

from rubicon.objc import (
    CGPoint,
    CGRect,
    CGSize,
    NSObject,
    objc_id,
    objc_method,
    objc_property,
    send_super,
)
from travertino.size import at_least

import toga
from toga.constants import FlashMode
from toga.widgets.camerapreview import target_frame

# for classes that need to be monkeypatched for testing
from toga_iOS import libs as iOS
from toga_iOS.libs import (
    AVAuthorizationStatus,
    AVCaptureDevicePosition,
    AVCaptureDeviceTypeBuiltInWideAngleCamera,
    AVCaptureFlashMode,
    AVLayerVideoGravityResizeAspectFill,
    AVMediaTypeVideo,
    CAShapeLayer,
    UIBezierPath,
    UIColor,
    UIImage,
    UIImagePickerControllerCameraDevice,
    UIView,
    dispatch_get_main_queue,
    kCAFillRuleEvenOdd,
)
from toga_iOS.widgets.base import Widget


class TogaCameraPreview(UIView):
    impl = objc_property(object, weak=True)

    @objc_method
    def layoutSubviews(self) -> None:
        send_super(__class__, self, "layoutSubviews")
        self.impl.layout()

    @objc_method
    def willMoveToWindow_(self, window) -> None:
        send_super(__class__, self, "willMoveToWindow:", window, argtypes=[objc_id])
        if window:
            # Only start the camera if the app already has permission; showing a
            # preview shouldn't ask for permission.
            self.impl.start()
        else:
            self.impl.stop()


class TogaPhotoCaptureDelegate(NSObject):
    @objc_method
    def captureOutput_didFinishProcessingPhoto_error_(
        self, output, photo, error
    ) -> None:
        self.result.set_result(
            None
            if error
            else toga.Image(UIImage.imageWithData(photo.fileDataRepresentation()))
        )


def native_flash_mode(flash):
    return {
        FlashMode.ON: AVCaptureFlashMode.On.value,
        FlashMode.OFF: AVCaptureFlashMode.Off.value,
    }.get(flash, AVCaptureFlashMode.Auto.value)


class CameraPreview(Widget):
    def create(self):
        self.native = TogaCameraPreview.alloc().init()
        self.native.impl = self
        self.native.backgroundColor = UIColor.blackColor
        self.native.clipsToBounds = True

        self.session = iOS.AVCaptureSession.alloc().init()
        self.device_input = None
        self.photo_output = None
        self.photo_delegate = None
        self.metadata_output = None

        self.preview_layer = iOS.AVCaptureVideoPreviewLayer.layerWithSession(
            self.session
        )
        self.preview_layer.videoGravity = AVLayerVideoGravityResizeAspectFill
        self.native.layer.addSublayer(self.preview_layer)

        # The target is drawn as two layers: the dimmed picture around the target,
        # and the target's outline.
        self.dim_layer = CAShapeLayer.layer()
        self.dim_layer.fillColor = UIColor.colorWithWhite(0, alpha=0.5).CGColor
        # The dimmed area is drawn as the whole picture plus the target; with the
        # even-odd rule, the target is left as a hole.
        self.dim_layer.fillRule = kCAFillRuleEvenOdd
        self.native.layer.addSublayer(self.dim_layer)

        self.outline_layer = CAShapeLayer.layer()
        self.outline_layer.fillColor = UIColor.clearColor.CGColor
        self.outline_layer.strokeColor = UIColor.whiteColor.CGColor
        self.outline_layer.lineWidth = 2
        self.native.layer.addSublayer(self.outline_layer)

        self.add_constraints()

    def set_device(self, device):
        # If the camera is already running, switch to the new device.
        if self.device_input is not None:
            self.connect_camera()

    def set_target(self, target):
        self.native.setNeedsLayout()

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)

    def capture_device(self):
        """The native capture device for the preview's camera, or None if there isn't
        one."""
        device = self.interface.device
        if device and device._impl.native == UIImagePickerControllerCameraDevice.Front:
            position = AVCaptureDevicePosition.Front.value
        else:
            position = AVCaptureDevicePosition.Back.value
        return iOS.AVCaptureDevice.defaultDeviceWithDeviceType(
            AVCaptureDeviceTypeBuiltInWideAngleCamera,
            mediaType=AVMediaTypeVideo,
            position=position,
        )

    def connect_camera(self):
        """Connect the preview's camera to the session.

        Returns True if the camera is connected; False if there's no camera.
        """
        capture_device = self.capture_device()
        if capture_device is None:
            return False

        self.session.beginConfiguration()
        if self.device_input is not None:
            self.session.removeInput(self.device_input)
        self.device_input = iOS.AVCaptureDeviceInput.deviceInputWithDevice(
            capture_device, error=None
        )
        self.session.addInput(self.device_input)
        if self.photo_output is None:
            self.photo_output = iOS.AVCapturePhotoOutput.alloc().init()
            self.session.addOutput(self.photo_output)
        self.session.commitConfiguration()
        return True

    def start(self, permission_requested=False):
        """Start the camera.

        The camera only starts if the app has permission to use it. If
        `permission_requested` is True, it also starts if permission hasn't been
        requested yet; the platform will ask for permission.

        Returns True if the camera is running; False if it can't start.
        """
        status = iOS.AVCaptureDevice.authorizationStatusForMediaType(AVMediaTypeVideo)
        allowed = {AVAuthorizationStatus.Authorized.value}
        if permission_requested:
            allowed.add(AVAuthorizationStatus.NotDetermined.value)

        if status in allowed and (self.device_input or self.connect_camera()):
            self.session.startRunning()
            return True
        return False

    def stop(self):
        # If a scan is using the preview, it carries on when the preview is shown
        # again.
        self.session.stopRunning()

    def layout(self):
        bounds = self.native.bounds
        self.preview_layer.frame = bounds
        self.dim_layer.frame = bounds
        self.outline_layer.frame = bounds

        target = self.interface.target
        if target is None:
            self.dim_layer.hidden = True
            self.outline_layer.hidden = True
        else:
            x, y, width, height = target_frame(
                target, bounds.size.width, bounds.size.height
            )
            target_rect = CGRect(CGPoint(x, y), CGSize(width, height))

            dim_path = UIBezierPath.bezierPathWithRect(bounds)
            dim_path.appendPath(UIBezierPath.bezierPathWithRect(target_rect))
            self.dim_layer.path = dim_path.CGPath
            self.dim_layer.hidden = False

            self.outline_layer.path = UIBezierPath.bezierPathWithRect(
                target_rect
            ).CGPath
            self.outline_layer.hidden = False

        self.update_scan_area()

    def update_scan_area(self):
        """Limit a scan to barcodes inside the target, if there is one."""
        if self.metadata_output is not None:
            if self.interface.target is None:
                rect = CGRect(CGPoint(0, 0), CGSize(1, 1))
            else:
                bounds = self.native.bounds
                x, y, width, height = target_frame(
                    self.interface.target, bounds.size.width, bounds.size.height
                )
                rect = self.preview_layer.metadataOutputRectOfInterestForRect(
                    CGRect(CGPoint(x, y), CGSize(width, height))
                )
            self.metadata_output.rectOfInterest = rect

    def start_scanning(self, delegate, metadata_types):
        """Start detecting barcodes. The camera must be running."""
        self.metadata_output = iOS.AVCaptureMetadataOutput.alloc().init()
        self.session.addOutput(self.metadata_output)
        # The types can only be set once the output has been added to the session.
        self.metadata_output.metadataObjectTypes = metadata_types
        self.metadata_output.setMetadataObjectsDelegate(
            delegate, queue=dispatch_get_main_queue()
        )
        self.update_scan_area()

    def stop_scanning(self):
        self.metadata_output.setMetadataObjectsDelegate(None, queue=None)
        self.session.removeOutput(self.metadata_output)
        self.metadata_output = None

    def take_photo(self, result, flash):
        if self.start(permission_requested=True):
            settings = iOS.AVCapturePhotoSettings.photoSettings()
            # Asking for a flash mode the camera doesn't support is an error.
            flash_mode = native_flash_mode(flash)
            settings.flashMode = (
                flash_mode
                if flash_mode in self.photo_output.supportedFlashModes
                else AVCaptureFlashMode.Off.value
            )

            self.photo_delegate = TogaPhotoCaptureDelegate.alloc().init()
            self.photo_delegate.result = result
            self.photo_output.capturePhotoWithSettings(
                settings, delegate=self.photo_delegate
            )
        else:
            warnings.warn("No camera is available", stacklevel=3)
            result.set_result(None)
