"""Small Windows-only helpers (modifier state probe, admin check)."""
from __future__ import annotations

import sys
from typing import Callable, Optional, Set


def make_modifier_probe() -> Optional[Callable[[], Set[str]]]:
    """Return a function that reports which modifiers are *really* held down.

    Used to heal the listener's own bookkeeping when a key-release was missed
    (for example after Win+L or a UAC prompt).
    """
    if sys.platform != "win32":
        return None
    import ctypes

    get_state = ctypes.windll.user32.GetAsyncKeyState
    get_state.argtypes = [ctypes.c_int]
    get_state.restype = ctypes.c_short
    codes = {"ctrl": (0x11,), "alt": (0x12,), "shift": (0x10,), "win": (0x5B, 0x5C)}

    def probe() -> Set[str]:
        return {n for n, vks in codes.items() if any(get_state(vk) & 0x8000 for vk in vks)}

    return probe


def is_admin() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False
