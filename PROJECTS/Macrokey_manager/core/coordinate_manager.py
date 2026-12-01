"""Monitor geometry and absolute screen-coordinate helpers.

All coordinates are physical pixels in Windows' virtual-screen space, so
secondary monitors left of / above the primary have negative values.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Callable, Optional, Sequence


@dataclass(frozen=True)
class Monitor:
    index: int
    left: int
    top: int
    width: int
    height: int
    primary: bool = False

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom

    def rect(self) -> list[int]:
        return [self.left, self.top, self.width, self.height]


def _windows_monitors() -> list[Monitor]:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
    found: list[tuple[int, int, int, int, bool]] = []
    proc_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT), ctypes.c_void_p
    )

    def callback(hmon, _hdc, rect, _data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        primary = bool(user32.GetMonitorInfoW(hmon, ctypes.byref(info)) and info.dwFlags & 1)
        r = rect.contents
        found.append((r.left, r.top, r.right - r.left, r.bottom - r.top, primary))
        return True

    user32.EnumDisplayMonitors(None, None, proc_type(callback), 0)
    found.sort(key=lambda m: (not m[4], m[0], m[1]))
    return [Monitor(i, *m) for i, m in enumerate(found)]


def _fallback_monitors() -> list[Monitor]:
    try:
        import pyautogui

        w, h = pyautogui.size()
        return [Monitor(0, 0, 0, int(w), int(h), True)]
    except Exception:
        return [Monitor(0, 0, 0, 1920, 1080, True)]


def default_monitor_provider() -> list[Monitor]:
    if sys.platform == "win32":
        try:
            found = _windows_monitors()
            if found:
                return found
        except Exception:
            pass
    return _fallback_monitors()


def default_cursor_provider() -> tuple[int, int]:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        pt = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return (pt.x, pt.y)
    try:
        import pyautogui

        p = pyautogui.position()
        return (int(p[0]), int(p[1]))
    except Exception:
        return (0, 0)


class CoordinateManager:
    def __init__(
        self,
        monitor_provider: Callable[[], Sequence[Monitor]] = default_monitor_provider,
        cursor_provider: Callable[[], tuple[int, int]] = default_cursor_provider,
    ):
        self._monitor_provider = monitor_provider
        self._cursor_provider = cursor_provider

    def monitors(self) -> list[Monitor]:
        return list(self._monitor_provider())

    def virtual_rect(self) -> tuple[int, int, int, int]:
        mons = self.monitors()
        left = min(m.left for m in mons)
        top = min(m.top for m in mons)
        return (left, top, max(m.right for m in mons) - left, max(m.bottom for m in mons) - top)

    def monitor_at(self, x: int, y: int) -> Optional[Monitor]:
        return next((m for m in self.monitors() if m.contains(x, y)), None)

    def is_on_screen(self, x: int, y: int) -> bool:
        return self.monitor_at(x, y) is not None

    def clamp(self, x: int, y: int) -> tuple[int, int]:
        """Nearest point that lies on a monitor."""
        best, best_d = (x, y), None
        for m in self.monitors():
            cx = min(max(x, m.left), m.right - 1)
            cy = min(max(y, m.top), m.bottom - 1)
            d = (cx - x) ** 2 + (cy - y) ** 2
            if best_d is None or d < best_d:
                best, best_d = (cx, cy), d
        return best

    def cursor_position(self) -> tuple[int, int]:
        return self._cursor_provider()

    def describe(self, x: int, y: int) -> str:
        m = self.monitor_at(x, y)
        if m is None:
            return "Outside all displays"
        tag = " (primary)" if m.primary else ""
        return f"Display {m.index + 1}{tag} · {m.width}×{m.height}"

    # ---- layout signature, used to notice resolution / arrangement changes
    def layout_signature(self) -> dict:
        mons = sorted(self.monitors(), key=lambda m: (m.left, m.top))
        return {"virtual": list(self.virtual_rect()), "monitors": [m.rect() for m in mons]}

    @staticmethod
    def layouts_equal(a: Optional[dict], b: Optional[dict]) -> bool:
        if not a or not b:
            return True  # nothing to compare against
        return list(a["virtual"]) == list(b["virtual"]) and sorted(map(list, a["monitors"])) == sorted(
            map(list, b["monitors"])
        )

    @staticmethod
    def rescale(x: int, y: int, old: dict, new: dict) -> tuple[int, int]:
        """Map a point proportionally from the old virtual screen to the new one."""
        ol, ot, ow, oh = old["virtual"]
        nl, nt, nw, nh = new["virtual"]
        if ow <= 0 or oh <= 0:
            return (x, y)
        return (nl + round((x - ol) * nw / ow), nt + round((y - ot) * nh / oh))
