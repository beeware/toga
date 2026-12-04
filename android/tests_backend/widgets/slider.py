from android.os import SystemClock
from android.view import MotionEvent
from java import jclass

from .base import SimpleProbe


class SliderProbe(SimpleProbe):
    native_class = jclass("com.google.android.material.slider.Slider")

    @property
    def position(self):
        return self.native.getValue() / self._max

    async def change(self, position):
        self.native.setValue(round(position * self._max))

    @property
    def tick_count(self):
        if self.native.isTickVisible():
            return self._max + 1
        else:
            return None

    @property
    def height(self):
        # The native slider always has the same height, and is centered vertically in
        # its container, so report the height the layout gives the widget.
        return round(self.native_toplevel.getHeight() / self.scale_factor)

    @property
    def _max(self):
        # The native slider always starts from 0.
        return round(self.native.getValueTo())

    async def press(self):
        self.native.onTouchEvent(self.motion_event(MotionEvent.ACTION_DOWN))

    async def release(self):
        # The native slider only reports a release that follows a press.
        self.native.onTouchEvent(self.motion_event(MotionEvent.ACTION_DOWN))
        self.native.onTouchEvent(self.motion_event(MotionEvent.ACTION_UP))

    def motion_event(self, action):
        time = SystemClock.uptimeMillis()
        return MotionEvent.obtain(
            time,  # downTime
            time,  # eventTime
            action,
            self.width / 2,
            self.height / 2,
            0,  # metaState
        )
