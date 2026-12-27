import warnings

from rubicon.objc import (
    NSObject,
    NSPoint,
    NSRect,
    NSSize,
    objc_id,
    objc_method,
    objc_property,
    send_super,
)
from travertino.size import at_least

import toga
from toga.widgets.camerapreview import target_frame

# for classes that need to be monkeypatched for testing
from toga_cocoa import libs as cocoa
from toga_cocoa.hardware.camera import native_flash_mode
from toga_cocoa.images import nsdata_to_bytes
from toga_cocoa.libs import (
    AVAuthorizationStatus,
    AVCaptureFlashMode,
    AVLayerVideoGravityResizeAspectFill,
    AVMediaTypeVideo,
    CALayer,
    NSColor,
    NSView,
    dispatch_get_main_queue,
)
from toga_cocoa.widgets.base import Widget


class TogaCameraPreview(NSView):
    impl = objc_property(object, weak=True)

    @objc_method
    def setFrameSize_(self, size: NSSize) -> None:
        send_super(__class__, self, "setFrameSize:", size, argtypes=[NSSize])
        self.impl.layout()

    @objc_method
    def viewWillMoveToWindow_(self, window) -> None:
        send_super(__class__, self, "viewWillMoveToWindow:", window, argtypes=[objc_id])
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
            else toga.Image(nsdata_to_bytes(photo.fileDataRepresentation()))
        )


class CameraPreview(Widget):
    def create(self):
        self.native = TogaCameraPreview.alloc().init()
        self.native.impl = self
        self.native.wantsLayer = True
        self.native.layer.backgroundColor = NSColor.blackColor.CGColor
        self.native.layer.masksToBounds = True

        self.session = cocoa.AVCaptureSession.alloc().init()
        self.device_input = None
        self.photo_output = None
        self.photo_delegate = None
        self.metadata_output = None

        self.preview_layer = cocoa.AVCaptureVideoPreviewLayer.layerWithSession(
            self.session
        )
        self.preview_layer.videoGravity = AVLayerVideoGravityResizeAspectFill
        self.native.layer.addSublayer(self.preview_layer)

        # The target is drawn as two layers: the dimmed picture around the target,
        # drawn as a border that is wide enough to cover the picture, and the target's
        # outline.
        self.dim_layer = CALayer.layer()
        self.dim_layer.borderColor = NSColor.colorWithWhite(0, alpha=0.5).CGColor
        self.native.layer.addSublayer(self.dim_layer)

        self.outline_layer = CALayer.layer()
        self.outline_layer.borderColor = NSColor.whiteColor.CGColor
        self.outline_layer.borderWidth = 2
        self.native.layer.addSublayer(self.outline_layer)

        self.add_constraints()

    def set_device(self, device):
        # If the camera is already running, switch to the new device.
        if self.device_input is not None:
            self.connect_camera()

    def set_target(self, target):
        self.layout()

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)

    def connect_camera(self):
        """Connect the preview's camera to the session.

        Returns True if the camera is connected; False if there's no camera.
        """
        device = self.interface.device
        capture_device = (
            device._impl.native
            if device
            else cocoa.AVCaptureDevice.defaultDeviceWithMediaType(AVMediaTypeVideo)
        )
        if capture_device is None:
            return False

        self.session.beginConfiguration()
        if self.device_input is not None:
            self.session.removeInput(self.device_input)
        self.device_input = cocoa.AVCaptureDeviceInput.deviceInputWithDevice(
            capture_device, error=None
        )
        self.session.addInput(self.device_input)
        if self.photo_output is None:
            self.photo_output = cocoa.AVCapturePhotoOutput.alloc().init()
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
        status = cocoa.AVCaptureDevice.authorizationStatusForMediaType(AVMediaTypeVideo)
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

        target = self.interface.target
        if target is None:
            self.dim_layer.hidden = True
            self.outline_layer.hidden = True
        else:
            x, y, width, height = target_frame(
                target, bounds.size.width, bounds.size.height
            )
            margin = max(bounds.size.width, bounds.size.height)
            self.dim_layer.frame = NSRect(
                NSPoint(x - margin, y - margin),
                NSSize(width + 2 * margin, height + 2 * margin),
            )
            self.dim_layer.borderWidth = margin
            self.dim_layer.hidden = False

            self.outline_layer.frame = NSRect(NSPoint(x, y), NSSize(width, height))
            self.outline_layer.hidden = False

        self.update_scan_area()

    def update_scan_area(self):
        """Limit a scan to barcodes inside the target, if there is one."""
        if self.metadata_output is not None:
            if self.interface.target is None:
                rect = NSRect(NSPoint(0, 0), NSSize(1, 1))
            else:
                bounds = self.native.bounds
                x, y, width, height = target_frame(
                    self.interface.target, bounds.size.width, bounds.size.height
                )
                rect = self.preview_layer.metadataOutputRectOfInterestForRect(
                    NSRect(NSPoint(x, y), NSSize(width, height))
                )
            self.metadata_output.rectOfInterest = rect

    def start_scanning(self, delegate, metadata_types):
        """Start detecting barcodes. The camera must be running."""
        self.metadata_output = cocoa.AVCaptureMetadataOutput.alloc().init()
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
            settings = cocoa.AVCapturePhotoSettings.photoSettings()
            # Asking for a flash mode the camera doesn't support is an error.
            flash_mode = native_flash_mode(flash).value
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
