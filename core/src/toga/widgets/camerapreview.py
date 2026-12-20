from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from toga.constants import BarcodeFormat, ScanTarget

from .base import StyleT, Widget

if TYPE_CHECKING:
    from toga.hardware.camera import CameraDevice


def target_frame(
    target: ScanTarget, width: float, height: float
) -> tuple[float, float, float, float]:
    """Compute where a target is drawn in a camera picture of the given size.

    For use by backends, so that every platform draws targets the same way.

    :param target: The target to draw.
    :param width: The width of the camera picture.
    :param height: The height of the camera picture.
    :returns: The (x, y, width, height) of the target, centered in the picture.
    """
    target_width = min(width, height) * 2 / 3
    if target == ScanTarget.SQUARE:
        target_height = target_width
    else:
        target_height = target_width / 3
    return (
        (width - target_width) / 2,
        (height - target_height) / 2,
        target_width,
        target_height,
    )


# Barcodes that are much wider than they are tall.
WIDE_FORMATS = {
    BarcodeFormat.CODE128,
    BarcodeFormat.EAN13,
    BarcodeFormat.EAN8,
    BarcodeFormat.PDF417,
}


def scan_target(code_types: list[BarcodeFormat]) -> ScanTarget:
    """Choose the target a full-screen scanner shows for the given barcode types.

    For use by backends, so that every platform chooses the same way.

    :param code_types: The types of barcodes being scanned for.
    :returns: `ScanTarget.WIDE` if every type is a wide barcode, otherwise
        `ScanTarget.SQUARE`.
    """
    if set(code_types) <= WIDE_FORMATS:
        return ScanTarget.WIDE
    return ScanTarget.SQUARE


class CameraPreview(Widget):
    def __init__(
        self,
        id: str | None = None,
        style: StyleT | None = None,
        device: CameraDevice | None = None,
        target: ScanTarget | None = None,
        **kwargs,
    ):
        """Create a new CameraPreview widget.

        :param id: The ID for the widget.
        :param style: A style object. If no style is provided, a default style will be
            applied to the widget.
        :param device: The camera to show. If not provided, the default camera is
            used.
        :param target: The target to draw over the camera picture, if any.
        :param kwargs: Initial [Pack](/reference/api/style/pack.md) style properties.
            These override matching properties on the `style` argument.
        """
        super().__init__(id, style, **kwargs)

        self.device = device
        self.target = target

    def _create(self) -> Any:
        return self.factory.CameraPreview(interface=self)

    @property
    def enabled(self) -> Literal[True]:
        """Is the widget currently enabled? i.e., can the user interact with the widget?

        CameraPreview widgets cannot be disabled; this property will always return
        True; any attempt to modify it will be ignored.
        """
        return True

    @enabled.setter
    def enabled(self, value: object) -> None:
        pass

    def focus(self) -> None:
        """No-op; CameraPreview cannot accept input focus."""

    @property
    def device(self) -> CameraDevice | None:
        """The camera shown in the preview.

        `None` means the default camera.
        """
        return self._device

    @device.setter
    def device(self, device: CameraDevice | None) -> None:
        self._device = device
        self._impl.set_device(device)

    @property
    def target(self) -> ScanTarget | None:
        """The target drawn over the camera picture, to show where to aim at a barcode.

        During a scan that uses this preview, only barcodes inside the target are
        detected. `None` means no target is drawn, and barcodes anywhere in the picture
        are detected.
        """
        return self._target

    @target.setter
    def target(self, target: ScanTarget | None) -> None:
        self._target = target
        self._impl.set_target(target)
