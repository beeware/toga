from unittest.mock import Mock

from toga_gtk.libs import GTK_VERSION, Gdk, Gtk

from .base import SimpleProbe


class SliderProbe(SimpleProbe):
    native_class = Gtk.Scale

    @property
    def position(self):
        assert self.native.get_draw_value() is False
        return (self.native.get_value() - self._min) / (self._max - self._min)

    async def change(self, position):
        self.native.emit(
            "change-value",
            Gtk.ScrollType.JUMP,
            self._min + (position * (self._max - self._min)),
        )

    @property
    def tick_count(self):
        # There is no get_marks method, nor any other way of getting that information as
        # far as I can see.
        raise NotImplementedError()

    @property
    def _min(self):
        return self.impl.adj.get_lower()

    @property
    def _max(self):
        return self.impl.adj.get_upper()

    def _send_event(self, event_type):
        # GTK4 events can't be created from Python, so pass the handler a stand-in for
        # the controller that delivers them.
        controller = Mock()
        controller.get_current_event().get_event_type.return_value = event_type
        self.impl.gtk_on_event(controller, None)

    async def press(self):
        if GTK_VERSION < (4, 0, 0):
            self.native.emit("button-press-event", Gdk.Event())
        else:
            self._send_event(Gdk.EventType.MOTION_NOTIFY)
            self._send_event(Gdk.EventType.BUTTON_PRESS)

    async def release(self):
        if GTK_VERSION < (4, 0, 0):
            self.native.emit("button-release-event", Gdk.Event())
        else:
            self._send_event(Gdk.EventType.BUTTON_RELEASE)
