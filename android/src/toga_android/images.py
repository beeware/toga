import logging
from pathlib import Path

from android.graphics import Bitmap, BitmapFactory, Matrix
from android.media import ExifInterface
from java.io import (
    ByteArrayInputStream,
    ByteArrayOutputStream,
    FileOutputStream,
    IOException,
)

from toga.images import ImageLoadError

# Mirror horizontally first, then rotate clockwise.
_EXIF_TRANSFORMS = {
    ExifInterface.ORIENTATION_FLIP_HORIZONTAL: (True, 0),
    ExifInterface.ORIENTATION_ROTATE_180: (False, 180),
    ExifInterface.ORIENTATION_FLIP_VERTICAL: (True, 180),
    ExifInterface.ORIENTATION_TRANSPOSE: (True, 270),
    ExifInterface.ORIENTATION_ROTATE_90: (False, 90),
    ExifInterface.ORIENTATION_TRANSVERSE: (True, 90),
    ExifInterface.ORIENTATION_ROTATE_270: (False, 270),
}


def _orient_bitmap(bitmap, data):
    try:
        exif = ExifInterface(ByteArrayInputStream(data))
        orientation = exif.getAttributeInt(
            ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL
        )
    except IOException as exc:
        logging.getLogger(__name__).warning("Unable to read EXIF orientation: %s", exc)
        return bitmap

    if orientation not in _EXIF_TRANSFORMS:
        return bitmap

    mirror, degrees = _EXIF_TRANSFORMS[orientation]
    matrix = Matrix()
    if mirror:
        matrix.setScale(-1, 1)
    matrix.postRotate(degrees)
    return Bitmap.createBitmap(
        bitmap, 0, 0, bitmap.getWidth(), bitmap.getHeight(), matrix, False
    )


class Image:
    RAW_TYPE = Bitmap

    def __init__(self, interface, data=None, raw=None):
        self.interface = interface

        if data:
            bitmap = BitmapFactory.decodeByteArray(data, 0, len(data))
            if bitmap is None:
                raise ImageLoadError
            self.native = _orient_bitmap(bitmap, data)
        else:
            self.native = raw

    def get_width(self):
        return self.native.getWidth()

    def get_height(self):
        return self.native.getHeight()

    def get_data(self):
        stream = ByteArrayOutputStream()
        self.native.compress(Bitmap.CompressFormat.PNG, 90, stream)
        return bytes(stream.toByteArray())

    def save(self, path):
        path = Path(path)
        try:
            format = {
                ".jpg": Bitmap.CompressFormat.JPEG,
                ".jpeg": Bitmap.CompressFormat.JPEG,
                ".png": Bitmap.CompressFormat.PNG,
            }[path.suffix.lower()]
            str_path = str(path)
        except KeyError as exc:
            raise ValueError(
                f"Don't know how to save image of type {path.suffix!r}"
            ) from exc

        out = FileOutputStream(str_path)
        self.native.compress(format, 90, out)
        out.flush()
        out.close()
