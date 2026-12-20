import warnings
import weakref
from pathlib import Path

from android import R
from android.app import Dialog
from android.content import Context, DialogInterface, Intent
from android.content.pm import PackageManager
from android.hardware.camera2 import CameraCharacteristics, CameraMetadata
from android.provider import MediaStore
from android.view import Gravity, View, ViewGroup
from android.widget import Button, FrameLayout
from androidx.core.content import FileProvider
from java import dynamic_proxy
from java.io import File

import toga
from toga.widgets.camerapreview import scan_target


class CameraDevice:
    def __init__(self, manager, id):
        self._manager = manager
        self._id = id

    def id(self):
        return self._id

    def lens_facing(self):
        characteristics = self._manager.getCameraCharacteristics(self._id)
        return characteristics.get(CameraCharacteristics.LENS_FACING)

    def name(self):
        facing = {
            CameraMetadata.LENS_FACING_FRONT: "Front",
            CameraMetadata.LENS_FACING_BACK: "Back",
            CameraMetadata.LENS_FACING_EXTERNAL: "External",
            None: "Unknown",
        }[self.lens_facing()]

        return f"Camera {self._id} ({facing})"

    def has_flash(self):
        characteristics = self._manager.getCameraCharacteristics(self._id)
        return characteristics.get(CameraCharacteristics.FLASH_INFO_AVAILABLE)


class TogaScannerListener(
    dynamic_proxy(View.OnClickListener, DialogInterface.OnCancelListener)
):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onClick(self, view):
        # The Cancel button cancels the scanner, as the Back button does.
        self.impl._scan_dialog.cancel()

    def onCancel(self, dialog):
        self.impl.stop_scanning()


class Camera:
    CAMERA_PERMISSION = "android.permission.CAMERA"

    def __init__(self, interface):
        self.interface = interface

        # Does the device have a camera?
        self.context = self.interface.app._impl.native.getApplicationContext()
        self.has_camera = self.context.getPackageManager().hasSystemFeature(
            PackageManager.FEATURE_CAMERA
        )
        self.manager = self.context.getSystemService(Context.CAMERA_SERVICE)

        self._scan_preview = None
        self._scan_dialog = None
        self._scan_future = None
        self._scan_continuous = False

    def has_permission(self):
        result = self.interface.app._impl._native_checkSelfPermission(
            Camera.CAMERA_PERMISSION
        )
        return result == PackageManager.PERMISSION_GRANTED

    def request_permission(self, future):
        def request_complete(permissions, results):
            # Map the permissions to their result
            perms = dict(zip(permissions, results, strict=False))
            try:
                result = (
                    perms[Camera.CAMERA_PERMISSION] == PackageManager.PERMISSION_GRANTED
                )
            except KeyError:  # pragma: no cover
                # This shouldn't ever happen - we shouldn't get a completion of a camera
                # permission request that doesn't include the camera permission - but
                # just in case, we'll assume if it's not there, it failed.
                result = False
            future.set_result(result)

        self.interface.app._impl.request_permissions(
            [Camera.CAMERA_PERMISSION],
            on_complete=request_complete,
        )

    def get_devices(self):
        return [
            CameraDevice(manager=self.manager, id=ident)
            for ident in self.manager.getCameraIdList()
        ]

    def take_photo(self, result, device, flash, preview):
        if preview is not None:
            if not self.has_permission():
                raise PermissionError("App does not have permission to take photos")
            preview._impl.take_photo(result, flash)
        elif not self.has_camera:
            warnings.warn(
                "No camera is available",
                stacklevel=2,
            )
            result.set_result(None)
        elif self.has_permission():
            # We have permission; go directly to taking the photo.
            # The "shared" subfolder of the app's cache folder is
            # marked as a file provider. Ensure the folder exists.
            shared_folder = File(self.context.getCacheDir(), "shared")
            if not shared_folder.exists():
                shared_folder.mkdirs()

            # Create a temporary file in the shared folder,
            # and convert it to a URI using the app's fileprovider.
            photo_file = File.createTempFile("camera", ".jpg", shared_folder)
            photo_uri = FileProvider.getUriForFile(
                self.context,
                f"{self.interface.app.app_id}.fileprovider",
                photo_file,
            )

            def photo_taken(code, data):
                # Activity.RESULT_CANCELED == 0
                if code:
                    photo = toga.Image(Path(photo_file.getAbsolutePath()))
                    result.set_result(photo)
                else:
                    result.set_result(None)

            intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
            intent.putExtra(MediaStore.EXTRA_OUTPUT, photo_uri)
            self.interface.app._impl.start_activity(intent, on_complete=photo_taken)
        else:
            raise PermissionError("App does not have permission to take photos")

    def is_scanning(self):
        return self._scan_preview is not None

    def start_scanning(self, future, device, code_types, continuous, preview):
        if not self.has_permission():
            raise PermissionError("App does not have permission to take photos")

        # Without a preview, scan in a full-screen scanner, with a preview of its own.
        full_screen = preview is None
        if full_screen:
            preview = toga.CameraPreview(device=device, target=scan_target(code_types))

        if preview._impl.start(permission_requested=True):
            self._scan_preview = preview
            self._scan_dialog = self._show_scanner(preview) if full_screen else None
            self._scan_future = future
            self._scan_continuous = continuous
            preview._impl.start_scanning(self._handle_detection, code_types)
        else:
            warnings.warn("No camera is available", stacklevel=2)
            future.set_result(None)

    def _show_scanner(self, preview):
        """Show a full-screen scanner, showing the preview, with a Cancel button."""
        activity = self.interface.app._impl.native
        listener = TogaScannerListener(self)

        layout = FrameLayout(activity)
        # Keep the preview and the Cancel button clear of the status bar, and of any
        # camera cutout in the screen.
        layout.setFitsSystemWindows(True)
        layout.addView(
            preview._impl.native,
            FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT,
            ),
        )

        cancel_button = Button(activity)
        cancel_button.setText("Cancel")
        cancel_button.setOnClickListener(listener)
        button_params = FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT,
            ViewGroup.LayoutParams.WRAP_CONTENT,
            Gravity.TOP | Gravity.START,
        )
        margin = preview._impl.scale_in(16)
        button_params.setMargins(margin, margin, margin, margin)
        layout.addView(cancel_button, button_params)

        dialog = Dialog(activity, R.style.Theme_Black_NoTitleBar)
        dialog.setContentView(layout)
        dialog.setOnCancelListener(listener)
        dialog.show()
        return dialog

    def stop_scanning(self):
        self._finish_scan(None)

    def _finish_scan(self, result):
        if self._scan_preview is not None:
            self._scan_preview._impl.stop_scanning()
            if self._scan_dialog is not None:
                self._scan_dialog.dismiss()
            self._scan_future.set_result(result)

            self._scan_preview = None
            self._scan_dialog = None
            self._scan_future = None

    def _handle_detection(self, content):
        # A detection may already be queued when scanning stops.
        if self.is_scanning():
            self.interface.on_detection(content=content)
            if not self._scan_continuous:
                self._finish_scan(content)
