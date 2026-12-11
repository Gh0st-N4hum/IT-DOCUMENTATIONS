"""Moves the cursor and performs clicks. The backend is injectable for tests."""
from __future__ import annotations

import sys
import time
from typing import Callable, Optional, Protocol

from .coordinate_manager import CoordinateManager
from .logging_setup import get_logger
from .models import MouseAction

log = get_logger("mouse")


class MouseError(RuntimeError):
    """A mouse action could not be carried out safely."""


class MouseBackend(Protocol):
    def move_to(self, x: int, y: int) -> None: ...
    def position(self) -> tuple[int, int]: ...
    def click(self, button: str, clicks: int, interval: float) -> None: ...


class PyAutoGuiBackend:
    """PyAutoGUI implementation. Imported lazily so tests never touch the desktop."""

    def __init__(self) -> None:
        try:
            import pyautogui
        except Exception as exc:
            raise MouseError(f"PyAutoGUI is not available: {exc}") from exc
        pyautogui.FAILSAFE = False  # we provide our own emergency stop; (0,0) is a valid target
        pyautogui.PAUSE = 0
        self._pg = pyautogui

    def move_to(self, x: int, y: int) -> None:
        self._pg.moveTo(x, y, duration=0)

    def move_to_fallback(self, x: int, y: int) -> None:
        """Direct Win32 call, used if PyAutoGUI's move did not land."""
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.SetCursorPos(int(x), int(y))
        else:
            self.move_to(x, y)

    def position(self) -> tuple[int, int]:
        p = self._pg.position()
        return (int(p[0]), int(p[1]))

    def click(self, button: str, clicks: int, interval: float) -> None:
        self._pg.click(button=button, clicks=clicks, interval=interval)


_BUTTONS = {
    MouseAction.LEFT_CLICK.value: ("left", 1),
    MouseAction.DOUBLE_CLICK.value: ("left", 2),
    MouseAction.RIGHT_CLICK.value: ("right", 1),
}


class MouseController:
    POSITION_TOLERANCE = 2  # px; DPI rounding can leave the cursor 1px off

    def __init__(
        self,
        backend: Optional[MouseBackend] = None,
        coords: Optional[CoordinateManager] = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._backend = backend
        self.coords = coords
        self._sleep = sleep
        self._clock = clock

    @property
    def backend(self) -> MouseBackend:
        if self._backend is None:
            self._backend = PyAutoGuiBackend()
        return self._backend

    # ------------------------------------------------------------------ helpers
    def _nap(self, seconds: float, should_abort: Optional[Callable[[], bool]]) -> bool:
        """Sleep in short slices so an abort takes effect quickly. False if aborted."""
        end = self._clock() + seconds
        while True:
            if should_abort and should_abort():
                return False
            remaining = end - self._clock()
            if remaining <= 0:
                return True
            self._sleep(min(0.02, remaining))

    def _tween(self, x: int, y: int, duration: float, should_abort) -> bool:
        if duration <= 0.0:
            return True
        if duration < 0.02:
            return True
        sx, sy = self.backend.position()
        start = self._clock()
        while True:
            if should_abort and should_abort():
                return False
            t = (self._clock() - start) / duration
            if t >= 1.0:
                return True
            e = t * t * (3 - 2 * t)  # smoothstep
            self.backend.move_to(round(sx + (x - sx) * e), round(sy + (y - sy) * e))
            self._sleep(0.006)

    def _arrive(self, x: int, y: int) -> None:
        """Place the cursor exactly on target and verify; never click if it is elsewhere."""
        tol = self.POSITION_TOLERANCE
        for attempt in range(3):
            if attempt == 0:
                self.backend.move_to(x, y)
            else:
                getattr(self.backend, "move_to_fallback", self.backend.move_to)(x, y)
            self._sleep(0.005)
            px, py = self.backend.position()
            if abs(px - x) <= tol and abs(py - y) <= tol:
                return
        raise MouseError(
            f"The cursor could not be moved to ({x}, {y}); it is at ({px}, {py}). "
            "The foreground window may be running as administrator or the screen is locked."
        )

    # --------------------------------------------------------------------- API
    def perform(
        self,
        x: int,
        y: int,
        action: str = MouseAction.LEFT_CLICK.value,
        move_duration: float = 0.1,
        click_delay: float = 0.05,
        should_abort: Optional[Callable[[], bool]] = None,
    ) -> bool:
        """Move to (x, y) then act. Returns False if aborted before the click."""
        if action not in _BUTTONS and action != MouseAction.MOVE_ONLY.value:
            raise MouseError(f"Unknown mouse action {action!r}")
        if self.coords is not None and not self.coords.is_on_screen(x, y):
            raise MouseError(f"({x}, {y}) is outside every connected display.")
        if not self._tween(x, y, move_duration, should_abort):
            return False
        if should_abort and should_abort():
            return False
        self._arrive(x, y)
        if action == MouseAction.MOVE_ONLY.value:
            return True
        if click_delay > 0 and not self._nap(click_delay, should_abort):
            return False
        if should_abort and should_abort():
            return False
        button, clicks = _BUTTONS[action]
        self.backend.click(button, clicks, 0.05)
        log.debug("%s at (%s, %s)", action, x, y)
        return True
