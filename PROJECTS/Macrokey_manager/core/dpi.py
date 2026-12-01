"""DPI awareness. Must run before Qt or PyAutoGUI are imported.

With per-monitor-v2 awareness every coordinate Windows hands us (cursor
position, monitor rectangles) and every coordinate we give it (SetCursorPos)
is in *physical* pixels, regardless of the display-scaling percentage. That
is what makes saved coordinates reproducible on mixed-DPI multi-monitor setups.
"""
from __future__ import annotations

import sys


def enable_dpi_awareness() -> str:
    if sys.platform != "win32":
        return "not-windows"
    import ctypes
    from ctypes import wintypes

    try:  # Windows 10 1703+
        fn = ctypes.windll.user32.SetProcessDpiAwarenessContext
        fn.argtypes = [ctypes.c_void_p]
        fn.restype = wintypes.BOOL
        if fn(ctypes.c_void_p(-4)):  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            return "per-monitor-v2"
    except (AttributeError, OSError):
        pass
    try:  # Windows 8.1+
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
            return "per-monitor"
    except (AttributeError, OSError):
        pass
    try:  # Vista+
        if ctypes.windll.user32.SetProcessDPIAware():
            return "system"
    except (AttributeError, OSError):
        pass
    return "unchanged (already set by the host process)"
