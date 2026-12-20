from PIL import Image
from rubicon.objc import Block, NSMakeRect, objc_id

import toga
from toga_iOS.libs import UIGraphicsImageRenderer, UIImage

from .probe import BaseProbe


class ImageProbe(BaseProbe):
    def __init__(self, app, image):
        super().__init__()
        self.app = app
        self.image = image
        assert isinstance(self.image._impl.native, UIImage)

    def supports_extension(self, extension):
        return extension.lower() in {".jpg", ".jpeg", ".png"}

    def get_oriented_image(self):
        # UIImage applies orientation when drawn, not to its backing pixels.
        native = self.image._impl.native
        renderer = UIGraphicsImageRenderer.alloc().initWithSize(native.size)

        def draw(context):
            native.drawInRect(NSMakeRect(0, 0, *self.image.size))

        rendered = renderer.imageWithActions(Block(draw, None, objc_id))
        pixels = toga.Image(rendered).as_format(Image.Image)
        size = (int(self.image.width), int(self.image.height))
        return pixels.resize(size, Image.Resampling.NEAREST)
