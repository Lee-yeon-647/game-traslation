from dataclasses import dataclass

import mss
import numpy as np


@dataclass(frozen=True)
class Region:
    """물리 픽셀 좌표. 왼쪽·위 모니터가 있으면 음수가 될 수 있다."""

    left: int
    top: int
    width: int
    height: int

    def is_inside(self, monitor):
        return (
            self.left >= monitor["left"]
            and self.top >= monitor["top"]
            and self.left + self.width <= monitor["left"] + monitor["width"]
            and self.top + self.height <= monitor["top"] + monitor["height"]
        )


class ScreenCapture:
    """mss 핸들은 스레드에 묶이므로 캡처하는 스레드에서 만든다."""

    def __init__(self):
        self._grabber = mss.MSS()

    def fits_screen(self, region):
        return any(region.is_inside(monitor) for monitor in self._grabber.monitors[1:])

    def grab(self, region):
        shot = self._grabber.grab(
            {"left": region.left, "top": region.top, "width": region.width, "height": region.height}
        )
        return np.asarray(shot)[:, :, :3].copy()

    def close(self):
        self._grabber.close()
