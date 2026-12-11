"""Type text and send hotkeys using pyautogui.

This is kept separate from mouse_controller so the two can be tested and
swapped independently.

Design notes
  * pyautogui.write() types character by character.  interval=0 means no
    sleep between keys — as fast as the OS processes them.
  * pyautogui.hotkey() presses all keys simultaneously (holds modifiers,
    presses main key, releases all).  It is the right primitive for things
    like Ctrl+C, Ctrl+Alt+Delete, Win+D etc.
  * Special characters in text_payload (tab, newline, enter) are handled
    by splitting on them and sending pyautogui.press() for the control chars.
"""
from __future__ import annotations

import time
from typing import Callable, Optional

from core.logging_setup import get_logger

log = get_logger("keyboard_output")

# Map canonical key names to pyautogui key strings
_KEY_MAP = {
    "enter": "enter", "return": "enter", "tab": "tab", "esc": "escape",
    "backspace": "backspace", "delete": "delete", "insert": "insert",
    "home": "home", "end": "end", "pageup": "pageup", "pagedown": "pagedown",
    "up": "up", "down": "down", "left": "left", "right": "right",
    "space": "space", "printscreen": "printscreen", "scrolllock": "scrolllock",
    "pause": "pause", "capslock": "capslock", "numlock": "numlock",
    "f1": "f1", "f2": "f2", "f3": "f3", "f4": "f4", "f5": "f5",
    "f6": "f6", "f7": "f7", "f8": "f8", "f9": "f9", "f10": "f10",
    "f11": "f11", "f12": "f12",
    "ctrl": "ctrl", "alt": "alt", "shift": "shift", "win": "win",
    "numadd": "add", "numsub": "subtract", "nummul": "multiply",
    "numdiv": "divide", "numdec": "decimal",
}
for _i in range(10):
    _KEY_MAP[f"num{_i}"] = f"num{_i}"


def _pg():
    """Lazy import — keeps unit tests from touching pyautogui."""
    import pyautogui
    pyautogui.PAUSE = 0
    return pyautogui


def type_text(
    text: str,
    interval: float = 0.0,
    should_abort: Optional[Callable[[], bool]] = None,
) -> bool:
    """Type a string of characters. Returns False if aborted."""
    if not text:
        return True
    pg = _pg()
    # Split on special control characters we handle individually
    for ch in text:
        if should_abort and should_abort():
            return False
        if ch == "\n" or ch == "\r":
            pg.press("enter")
        elif ch == "\t":
            pg.press("tab")
        else:
            # write() handles normal printable characters including unicode
            # via the clipboard on Windows for reliability
            try:
                pg.write(ch, interval=0)
            except Exception:
                # Fallback: some special chars pyautogui can't type directly
                log.debug("pyautogui.write failed for char %r, trying press", ch)
                try:
                    pg.press(ch)
                except Exception:
                    log.warning("Could not type character %r", ch)
        if interval > 0:
            time.sleep(interval)
    return True


def send_hotkey(
    combo: str,
    should_abort: Optional[Callable[[], bool]] = None,
) -> bool:
    """Send a key combination like 'ctrl+c' or 'ctrl+alt+delete'.

    combo is our canonical form: 'ctrl+alt+f4', 'win+d', etc.
    """
    if should_abort and should_abort():
        return False
    parts = combo.lower().split("+")
    pg_keys = []
    for part in parts:
        mapped = _KEY_MAP.get(part)
        if mapped:
            pg_keys.append(mapped)
        elif len(part) == 1:
            pg_keys.append(part)
        else:
            log.warning("send_hotkey: unknown key segment %r in combo %r", part, combo)
            pg_keys.append(part)
    if not pg_keys:
        return False
    pg = _pg()
    try:
        pg.hotkey(*pg_keys)
        log.debug("hotkey: %s", " + ".join(pg_keys))
    except Exception as exc:
        log.error("hotkey failed for %r: %s", combo, exc)
        raise
    return True
