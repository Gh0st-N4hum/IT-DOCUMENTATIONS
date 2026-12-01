"""Canonical key names and key-combination handling.

A *combo* is a lowercase string such as ``"ctrl+alt+f1"``: zero or more
modifiers in fixed order (ctrl, alt, shift, win) followed by exactly one main
key. Matching is exact: ``f1`` does not fire while Ctrl is held.

Keys coming from pynput are resolved by Windows virtual-key code first. The
``char`` pynput reports is useless for hotkeys (Ctrl+A arrives as ``'\\x01'``,
Shift+1 as ``'!'``), the virtual-key code is not.
"""
from __future__ import annotations

import string
import sys
from typing import Iterable, Optional

MODIFIERS = ("ctrl", "alt", "shift", "win")

_LETTERS = tuple(string.ascii_lowercase)
_DIGITS = tuple(string.digits)
_FKEYS = tuple(f"f{i}" for i in range(1, 25))
_NUMPAD = tuple(f"num{i}" for i in range(10)) + ("numadd", "numsub", "nummul", "numdiv", "numdec")
_PUNCT = tuple(";=,-./`[\\]'")
_SPECIAL = (
    "space", "enter", "tab", "esc", "backspace", "delete", "insert", "home", "end",
    "pageup", "pagedown", "up", "down", "left", "right", "pause", "printscreen",
    "scrolllock", "capslock", "numlock", "menu",
)
MAIN_KEYS = frozenset(_LETTERS + _DIGITS + _FKEYS + _NUMPAD + _PUNCT + _SPECIAL)

# --- Windows virtual-key codes -> canonical names ---------------------------
VK_TO_NAME: dict[int, str] = {}
for _i, _c in enumerate(_DIGITS):
    VK_TO_NAME[0x30 + _i] = _c
for _i, _c in enumerate(_LETTERS):
    VK_TO_NAME[0x41 + _i] = _c
for _i in range(1, 25):
    VK_TO_NAME[0x6F + _i] = f"f{_i}"
for _i in range(10):
    VK_TO_NAME[0x60 + _i] = f"num{_i}"
VK_TO_NAME.update({
    0x6A: "nummul", 0x6B: "numadd", 0x6D: "numsub", 0x6E: "numdec", 0x6F: "numdiv",
    0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/", 0xC0: "`",
    0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'",
    0x08: "backspace", 0x09: "tab", 0x0D: "enter", 0x13: "pause", 0x14: "capslock",
    0x1B: "esc", 0x20: "space", 0x21: "pageup", 0x22: "pagedown", 0x23: "end",
    0x24: "home", 0x25: "left", 0x26: "up", 0x27: "right", 0x28: "down",
    0x2C: "printscreen", 0x2D: "insert", 0x2E: "delete", 0x5D: "menu",
    0x90: "numlock", 0x91: "scrolllock",
})
for _vk in (0x10, 0xA0, 0xA1):
    VK_TO_NAME[_vk] = "shift"
for _vk in (0x11, 0xA2, 0xA3):
    VK_TO_NAME[_vk] = "ctrl"
for _vk in (0x12, 0xA4, 0xA5):
    VK_TO_NAME[_vk] = "alt"
for _vk in (0x5B, 0x5C):
    VK_TO_NAME[_vk] = "win"

# pynput.keyboard.Key member names that differ from our canonical names
_ENUM_ALIASES = {
    "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
    "shift_l": "shift", "shift_r": "shift",
    "cmd": "win", "cmd_l": "win", "cmd_r": "win",
    "page_up": "pageup", "page_down": "pagedown", "caps_lock": "capslock",
    "num_lock": "numlock", "scroll_lock": "scrolllock", "print_screen": "printscreen",
}

_INPUT_ALIASES = {
    "control": "ctrl", "ctl": "ctrl", "option": "alt", "windows": "win", "super": "win",
    "cmd": "win", "meta": "win", "escape": "esc", "return": "enter", "del": "delete",
    "ins": "insert", "pgup": "pageup", "pgdn": "pagedown", "spacebar": "space",
    "prtsc": "printscreen", "bksp": "backspace",
}

_DISPLAY = {
    "esc": "Esc", "pageup": "Page Up", "pagedown": "Page Down", "printscreen": "Print Scr",
    "scrolllock": "Scroll Lock", "capslock": "Caps Lock", "numlock": "Num Lock",
    "numadd": "Num +", "numsub": "Num -", "nummul": "Num *", "numdiv": "Num /",
    "numdec": "Num .", "ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win",
    "backspace": "Backspace",
}


def key_name(key, use_vk: Optional[bool] = None) -> Optional[str]:
    """Canonical name of a pynput key object, or None if unsupported."""
    if use_vk is None:
        use_vk = sys.platform == "win32"
    enum_name = getattr(key, "name", None)
    if isinstance(enum_name, str):  # pynput.keyboard.Key member
        name = _ENUM_ALIASES.get(enum_name, enum_name)
        if name in MODIFIERS or name in MAIN_KEYS:
            return name
        vk = getattr(getattr(key, "value", None), "vk", None)
    else:  # pynput.keyboard.KeyCode
        vk = getattr(key, "vk", None)
    if use_vk and isinstance(vk, int) and vk in VK_TO_NAME:
        return VK_TO_NAME[vk]
    char = getattr(key, "char", None)
    if isinstance(char, str) and len(char) == 1:
        c = char.lower()
        if c in MAIN_KEYS:
            return c
    return None


def build_combo(modifiers: Iterable[str], main: str) -> str:
    mods = set(modifiers)
    return "+".join([m for m in MODIFIERS if m in mods] + [main])


def normalize_combo(text: str) -> str:
    """Parse user/JSON text such as ``"Ctrl + F1"`` into the canonical form."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("no key selected")
    mods: set[str] = set()
    main: Optional[str] = None
    for raw in text.lower().replace(" ", "").split("+"):
        if not raw:
            raise ValueError(f"malformed key combination {text!r}")
        name = _INPUT_ALIASES.get(raw, raw)
        if name in MODIFIERS:
            mods.add(name)
        elif name in MAIN_KEYS:
            if main is not None:
                raise ValueError("a combination may contain only one non-modifier key")
            main = name
        else:
            raise ValueError(f"unknown key {raw!r}")
    if main is None:
        raise ValueError("a combination needs a non-modifier key (for example F1)")
    return build_combo(mods, main)


def is_valid_combo(text: str) -> bool:
    try:
        normalize_combo(text)
        return True
    except ValueError:
        return False


def split_combo(combo: str) -> tuple[list[str], str]:
    parts = combo.split("+")
    return parts[:-1], parts[-1]


def display_key(name: str) -> str:
    if name in _DISPLAY:
        return _DISPLAY[name]
    if len(name) == 1:
        return name.upper()
    if name[0] == "f" and name[1:].isdigit():
        return name.upper()
    if name.startswith("num") and name[3:].isdigit():
        return f"Num {name[3:]}"
    return name.capitalize()


def format_combo(combo: str) -> str:
    if not combo:
        return "—"
    return " + ".join(display_key(p) for p in combo.split("+"))
