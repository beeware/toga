{{ component_header("CameraPreview", width=300) }}

## Usage

A CameraPreview shows the live picture from one of the device's cameras inside your app's own layout. It has no buttons or other controls. To capture a photo from the preview straight away, such as when the user presses a shutter button in your app, pass it to [`Camera.take_photo()`][toga.hardware.camera.Camera.take_photo]. To scan for barcodes in the preview's picture, without a full-screen scanner, pass it to [`Camera.start_scanning()`][toga.hardware.camera.Camera.start_scanning]:

```python
import toga
from toga.constants import BarcodeFormat, ScanTarget


class MyApp(toga.App):
    def startup(self):
        self.preview = toga.CameraPreview(target=ScanTarget.SQUARE, flex=1)
        ...

    async def take_picture(self, widget, **kwargs):
        photo = await self.camera.take_photo(preview=self.preview)

    def start_scan(self, widget, **kwargs):
        self.camera.start_scanning(
            code_types=BarcodeFormat.QR,
            preview=self.preview,
            on_detection=self.on_barcode,
            continuous=True,
        )

    def on_barcode(self, camera, content, **kwargs):
        self.label.text = content
```

A CameraPreview has no natural size, so you need to give it a size or `flex`. The camera picture fills the widget, and is cropped rather than stretched. The camera runs while the widget is in a window, and pauses while the app is in the background. The widget is blank until the app has permission to use the camera.

The `device` property chooses the camera to show; by default, the preview shows the default camera.

The `target` property draws a [`ScanTarget`][toga.constants.ScanTarget] over the camera picture, to show where to aim at a barcode. The rest of the picture is dimmed. The target shows whenever the widget shows the camera, so a user can line up a barcode before a scan starts. During a scan that uses the preview, only barcodes inside the target are detected.

## System requirements { #camerapreview-system-requires }

- Using CameraPreview on Android requires the CameraX and ZXing packages in your project's Gradle dependencies. Ensure your app declares dependencies on `androidx.camera:camera-camera2:1.7.0`, `androidx.camera:camera-view:1.7.0` and `com.google.zxing:core:3.5.4` or later.

## Notes

- A CameraPreview uses the [Camera][toga.hardware.camera.Camera] API, so the same camera permissions apply.

## Reference

::: toga.CameraPreview

::: toga.constants.ScanTarget
