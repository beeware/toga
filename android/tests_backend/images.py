from unittest.mock import patch

from android.graphics import Bitmap
from java.io import IOException
from PIL import Image

from .probe import BaseProbe


class ImageProbe(BaseProbe):
    def __init__(self, app, image):
        super().__init__(app)
        self.image = image
        assert isinstance(self.image._impl.native, Bitmap)

    def supports_extension(self, extension):
        return extension.lower() in {".jpg", ".jpeg", ".png"}

    @staticmethod
    def simulate_exif_error():
        # ExifInterface silently ignores most malformed tags. Force a read error.
        return patch("toga_android.images.ExifInterface", side_effect=IOException())

    def get_oriented_image(self):
        return self.image.as_format(Image.Image)
